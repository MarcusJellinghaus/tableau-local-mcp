"""Tests for the readers of a datasource's fields and calculated fields."""

from check_samples import sample_xml
from lxml import etree

from tableau_local_mcp.describe.datasources import (
    CalcInfo,
    FieldInfo,
    _read_calcs,
    _read_fields,
)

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
