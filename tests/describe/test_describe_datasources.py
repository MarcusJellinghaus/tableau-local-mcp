"""Tests for the readers of a datasource's fields, parameters, sets and custom SQL."""

from collections.abc import Callable
from pathlib import Path

from check_samples import sample_xml
from describe_samples import build_field_parts_sample
from lxml import etree
from set_samples import MIXED, set_group, top_set, union_filter

from tableau_local_mcp.describe.datasources import (
    CalcInfo,
    CustomSql,
    FieldInfo,
    InitialSql,
    ParameterInfo,
    SetInfo,
    _read_calcs,
    _read_custom_sql,
    _read_fields,
    _read_parameters,
    _read_sets,
)
from tableau_local_mcp.describe.field_parts import (
    FieldParts,
    _field_parts,
    _folders,
    _group_members,
    _hierarchies_with_folders,
    _parameter_aliases,
)
from tableau_local_mcp.workbook_io import _parse_workbook

_CALCS = """<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <column caption='Bin Size' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
      </column>
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Double' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 2' />
      </column>
      <column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' role='dimension' type='ordinal'>
        <calculation class='bin' decimals='0' formula='[Amount]' peg='0' size='500' />
      </column>
      <column caption='Amount (bin 2)' datatype='integer' name='[Amount (bin 2)]' role='dimension' type='ordinal'>
        <calculation class='bin' decimals='0' formula='[Amount]' peg='0' size-parameter='[Parameters].[Parameter 1]' />
      </column>
      <column caption='Region (group)' datatype='string' name='[Region (group)]' role='dimension' type='nominal'>
        <calculation class='categorical-bin' column='[Region]' new-bin='true'>
          <bin value='&quot;East&quot;'><value>&quot;East&quot;</value></bin>
        </calculation>
      </column>
    </datasource>
  </datasources>
</workbook>
"""


def _sample_datasource(*extra_columns: str) -> etree._Element:
    root = etree.fromstring(sample_xml().encode("utf-8"))
    ds = root.find("./datasources/datasource")
    assert ds is not None
    for xml in extra_columns:
        ds.append(etree.fromstring(xml))
    return ds


def test_fields_of_the_sample_with_their_roles_and_types() -> None:
    fields = _read_fields(_sample_datasource())

    assert [(f.key, f.role, f.datatype) for f in fields] == [
        ("Order Date", "dimension", "date"),
        ("Region", "dimension", "string"),
        ("Product", "dimension", "string"),
        ("Amount", "measure", "real"),
    ]


def test_a_raw_connection_field_gets_its_default_role() -> None:
    amount = _read_fields(_sample_datasource())[-1]

    assert amount == FieldInfo(
        key="Amount",
        internal="[Amount]",
        caption="Amount",
        label="Amount",
        role="measure",
        datatype="real",
        calculated=False,
        number_format="",
    )


def test_a_repeated_caption_gets_its_key_and_a_format_is_read() -> None:
    fields = _read_fields(
        _sample_datasource(
            "<column caption='Amount' datatype='real' default-format='*$#,##0' "
            "name='[Calculation_1]' role='measure' type='quantitative'>"
            "<calculation class='tableau' formula='[Amount] * 2' /></column>"
        )
    )

    by_key = {f.key: f for f in fields}
    assert len(fields) == 5
    assert by_key["Amount"].label == "Amount [Amount]"
    assert by_key["Calculation_1"] == FieldInfo(
        key="Calculation_1",
        internal="[Calculation_1]",
        caption="Amount",
        label="Amount [Calculation_1]",
        role="measure",
        datatype="real",
        calculated=True,
        number_format="$#,##0",
    )


def _calcs() -> dict[str, CalcInfo]:
    root = etree.fromstring(_CALCS)
    ds = root.find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None
    return {c.label: c for c in _read_calcs(root, ds)}


def test_calculated_field_shows_its_formula_by_caption() -> None:
    assert _calcs()["Double"] == CalcInfo(
        label="Double",
        internal="[Calculation_1]",
        datatype="real",
        kind="calculated",
        source="",
        formula="[Amount] * 2",
        bin_size="",
    )


def test_bin_with_a_size() -> None:
    assert _calcs()["Amount (bin)"] == CalcInfo(
        label="Amount (bin)",
        internal="[Amount (bin)]",
        datatype="integer",
        kind="bin",
        source="Amount",
        formula="",
        bin_size="size 500",
    )


def test_bin_with_a_size_parameter() -> None:
    calc = _calcs()["Amount (bin 2)"]

    assert (calc.kind, calc.source, calc.bin_size) == (
        "bin",
        "Amount",
        "size parameter [Parameters].[Parameter 1]",
    )


def test_group_names_its_field() -> None:
    calc = _calcs()["Region (group)"]

    assert (calc.kind, calc.source, calc.formula, calc.bin_size) == (
        "group",
        "Region",
        "",
        "",
    )


def test_calcs_keep_datasource_order() -> None:
    assert list(_calcs()) == [
        "Double",
        "Amount (bin)",
        "Amount (bin 2)",
        "Region (group)",
    ]


_PARAMETERS = """<datasource hasconnection='false' inline='true' name='Parameters'>
  <column caption='Threshold' datatype='real' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='0.2'>
    <calculation class='tableau' formula='0.2' />
    <range granularity='0.05' max='1' min='0' />
  </column>
  <column caption='Region' datatype='string' name='[Parameter 2]' param-domain-type='list' role='dimension' type='nominal' value='&quot;West&quot;'>
    <members><member value='&quot;West&quot;' /><member value='&quot;East&quot;' /><member value='&quot;Central&quot;' /></members>
  </column>
  <column datatype='integer' name='[Parameter 3]' role='measure' type='quantitative' />
</datasource>
"""


def _parameters() -> list[ParameterInfo]:
    return _read_parameters(etree.fromstring(_PARAMETERS))


def test_range_parameter_with_a_step() -> None:
    assert _parameters()[0] == ParameterInfo(
        caption="Threshold",
        internal="[Parameter 1]",
        datatype="real",
        value="0.2",
        domain="range",
        range_min="0",
        range_max="1",
        step="0.05",
        values=[],
    )


def test_list_parameter_keeps_file_order() -> None:
    param = _parameters()[1]

    assert (param.domain, param.range_min, param.step) == ("list", "", "")
    assert param.values == ['"West"', '"East"', '"Central"']


def test_parameter_without_value_or_caption() -> None:
    param = _parameters()[2]

    assert (param.caption, param.value, param.domain, param.values) == (
        "[Parameter 3]",
        None,
        "",
        [],
    )


_USER_NS = "http://www.tableausoftware.com/xml/user"


def _sets(*groups: str) -> list[SetInfo]:
    ds = etree.fromstring(
        f"<datasource xmlns:user='{_USER_NS}' name='federated.sales'>"
        + "".join(groups)
        + "</datasource>"
    )
    return _read_sets(ds)


def _manual(caption: str, members: list[str], mixed: bool = False) -> SetInfo:
    return SetInfo(
        caption=caption,
        internal=f"[{caption}]",
        form="manual",
        members=members,
        mixed=mixed,
        count="",
        field="[Region]",
        by_field="",
        size="",
    )


def test_manual_and_mixed_sets_read_their_members() -> None:
    sets = _sets(
        set_group("S", union_filter('"East"', '"West"')),
        set_group("Mix", MIXED),
    )

    assert sets == [_manual("S", ["East", "West"]), _manual("Mix", ["East"], True)]


def test_top_and_bottom_sets() -> None:
    top, bottom = _sets(top_set(), top_set(end="bottom").replace("Top", "Low"))

    assert top == SetInfo(
        caption="Top",
        internal="[Top]",
        form="top",
        members=None,
        mixed=False,
        count="5",
        field="[Region]",
        by_field="SUM([Amount])",
        size="",
    )
    assert (bottom.caption, bottom.form) == ("Low", "bottom")


def test_older_top_set_keeps_field_and_ranking_as_attributes() -> None:
    old = set_group(
        "Old",
        "<groupfilter count='3' end='top' field='[Region]' function='end' "
        "units='records' user:ui-filter-by-field='SUM([Amount])' />",
    )

    (info,) = _sets(old)

    assert (info.form, info.count, info.field, info.by_field) == (
        "top",
        "3",
        "[Region]",
        "SUM([Amount])",
    )


def test_bin_set_and_other_forms() -> None:
    bucket = set_group(
        "Bin",
        "<groupfilter expression='[Amount]' function='bucket'>"
        "<groupfilter expression='100' function='bucket-size' /></groupfilter>",
    )
    other = set_group("Other", "<groupfilter function='except' />")
    empty = set_group("Empty", "")

    bin_set, other_set, empty_set = _sets(bucket, other, empty)

    assert (bin_set.form, bin_set.field, bin_set.size, bin_set.members) == (
        "bin",
        "[Amount]",
        "100",
        None,
    )
    assert other_set.form == "except"
    assert empty_set.form == "no definition"


def _federated(named: str, relations: str = "") -> etree._Element:
    return etree.fromstring(
        "<datasource caption='Sales' name='federated.sales'>"
        f"<connection class='federated'><named-connections>{named}</named-connections>"
        f"{relations}</connection></datasource>"
    )


def _named(name: str, caption: str, attrs: str = "") -> str:
    return (
        f"<named-connection caption='{caption}' name='{name}'>"
        f"<connection class='postgres' server='db' {attrs} /></named-connection>"
    )


def _query(name: str, sql: str, connection: str = "pg.1") -> str:
    return f"<relation connection='{connection}' name='{name}' type='text'>{sql}</relation>"


def test_two_connections_label_their_queries_and_a_repeat_is_read_once() -> None:
    ds = _federated(
        _named("pg.1", "db1") + _named("pg.2", "db2"),
        _query("Q", "SELECT 1")
        + _query("Q", " SELECT 1 ")
        + _query("R", "SELECT 2", "pg.2"),
    )

    queries, initial = _read_custom_sql(ds)

    assert queries == [
        CustomSql(name="Q", label="db1", sql="SELECT 1"),
        CustomSql(name="R", label="db2", sql="SELECT 2"),
    ]
    assert initial == []


def test_one_connection_gives_no_label() -> None:
    queries, _ = _read_custom_sql(
        _federated(_named("pg.1", "db1"), _query("Q", "SELECT 1"))
    )

    assert queries == [CustomSql(name="Q", label="", sql="SELECT 1")]


def test_initial_sql_text_is_read() -> None:
    ds = _federated(
        _named("pg.1", "db1", "one-time-sql='SET ROLE a' initial-sql='SET ROLE b'")
    )

    _, initial = _read_custom_sql(ds)

    assert initial == [InitialSql(label="db1", text="SET ROLE a\nSET ROLE b")]


def test_a_caption_holding_a_password_is_hidden_in_the_label() -> None:
    ds = _federated(
        _named("pg.1", "Server=h;Pwd=marker", "initial-sql='SET ROLE a'")
        + _named("pg.2", "db2"),
        _query("Q", "SELECT 1"),
    )

    queries, initial = _read_custom_sql(ds)

    assert queries == [CustomSql(name="Q", label="pg.1", sql="SELECT 1")]
    assert initial == [InitialSql(label="pg.1", text="SET ROLE a")]


def _prepared(
    tmp_path: Path, run_tool: Callable[..., str]
) -> tuple[etree._Element, etree._Element]:
    root = _parse_workbook(str(build_field_parts_sample(tmp_path, run_tool))).getroot()
    ds = root.find("./datasources/datasource[@caption='demo']")
    params = root.find("./datasources/datasource[@name='Parameters']")
    assert ds is not None and params is not None
    return ds, params


def test_field_parts_of_the_prepared_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    ds, _ = _prepared(tmp_path, run_tool)

    parts = _field_parts(ds, _read_fields(ds))

    assert parts["Amount"] == FieldParts(
        hidden=True, description="Amount in EUR", aliases=[], folder=""
    )
    assert parts["Product"] == FieldParts(
        hidden=False, description="", aliases=[], folder=""
    )
    assert parts["Region"] == FieldParts(
        hidden=False,
        description="Sales region of the order",
        aliases=[("East", "Eastern"), ("West", "Western")],
        folder="Geography",
    )
    assert parts["Order Date"] == FieldParts(
        hidden=True, description="", aliases=[], folder="Geography"
    )
    assert parts["Region Group"] == FieldParts(
        hidden=False, description="", aliases=[], folder=""
    )


def test_groups_hierarchies_and_parameter_aliases_of_the_prepared_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    ds, params = _prepared(tmp_path, run_tool)
    group = ds.find("column[@name='[Region Group]']")
    level = params.find("column")
    assert group is not None and level is not None

    assert _group_members(group) == [("East+", ["East", "North"]), ("Other", [])]
    assert _hierarchies_with_folders(ds) == [
        ("Places", ["[Region]", "[Product]"], "Geography")
    ]
    assert _parameter_aliases(level) == [("High", "Hoch"), ("Low", "Niedrig")]


_PARTS = """<datasource caption='Sales' name='federated.sales'>
  <column caption='Day' datatype='date' hidden='true' name='[Day]' role='dimension' type='ordinal'>
    <aliases><alias key='#2025-02-01#' value='Feb' /><alias key='#2025-01-01#' value='Jan' /></aliases>
  </column>
  <column caption='Region' datatype='string' hidden='false' name='[Region]' role='dimension' type='nominal'>
    <desc><formatted-text><run>Line one&#198;&#10;</run><run>line two</run></formatted-text></desc>
  </column>
  <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
  <folders-common>
    <folder name='Money'><folder-item name='[Amount]' type='field' /></folder>
    <folder name='Odd'><folder-item name='[Day]' type='unknown' /></folder>
  </folders-common>
  <datasource-dependencies datasource='federated.sales'>
    <column caption='Copy' datatype='real' hidden='true' name='[Amount]' role='measure' type='quantitative'>
      <desc><formatted-text><run>Not this one</run></formatted-text></desc>
    </column>
  </datasource-dependencies>
</datasource>"""


def test_field_parts_of_xsd_variants_and_not_of_the_dependency_copy() -> None:
    ds = etree.fromstring(_PARTS)

    parts = _field_parts(ds, _read_fields(ds))

    assert parts == {
        "Day": FieldParts(
            hidden=True,
            description="",
            aliases=[("2025-01-01", "Jan"), ("2025-02-01", "Feb")],
            folder="",
        ),
        "Region": FieldParts(
            hidden=False, description="Line one line two", aliases=[], folder=""
        ),
        "Amount": FieldParts(hidden=False, description="", aliases=[], folder="Money"),
    }
    assert _folders(ds, "field") == {"Amount": "Money"}
    assert [f.caption for f in _read_fields(ds)] == ["Day", "Region", "Amount"]


def test_a_hierarchy_in_no_folder_and_a_column_that_is_no_group() -> None:
    ds = etree.fromstring(
        "<datasource name='x'><column name='[A]' role='dimension'>"
        "<calculation class='tableau' formula='1' /></column>"
        "<drill-paths><drill-path name='Loose'><field>[A]</field></drill-path>"
        "</drill-paths></datasource>"
    )
    col = ds.find("column")
    assert col is not None

    assert _hierarchies_with_folders(ds) == [("Loose", ["[A]"], "")]
    assert _group_members(col) == []


def test_a_field_and_a_hierarchy_of_one_name_have_their_own_folders() -> None:
    ds = etree.fromstring(
        "<datasource name='x'>"
        "<column name='[Geo]' role='dimension' datatype='string' />"
        "<drill-paths><drill-path name='Geo'><field>[A]</field></drill-path>"
        "</drill-paths><folders-common><folder name='Paths'>"
        "<folder-item name='[Geo]' type='drillpath' /></folder></folders-common>"
        "</datasource>"
    )

    assert _field_parts(ds, _read_fields(ds))["Geo"].folder == ""
    assert _hierarchies_with_folders(ds) == [("Geo", ["[A]"], "Paths")]


def test_a_parameter_alias_in_aliases_wins_over_the_member_attribute() -> None:
    col = etree.fromstring(
        "<column name='[Parameter 1]'><aliases><alias key='1' value='One' /></aliases>"
        "<members><member alias='Uno' value='1' /><member alias='Two' value='2' />"
        "<member value='3' /></members></column>"
    )

    assert _parameter_aliases(col) == [("1", "One"), ("2", "Two")]
