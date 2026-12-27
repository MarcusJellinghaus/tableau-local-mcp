"""The checks for hidden fields on sheets, sets named like a field and groups behind none:."""

from lxml import etree

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.references import field_form_findings
from tableau_local_mcp.checks.report import line
from tableau_local_mcp.checks.run import check_root

DS = "federated.1"

_COLUMNS = """
<column datatype='string' name='[Region]' role='dimension' type='nominal' />
<column datatype='string' name='[Product]' role='dimension' type='nominal' />
<column datatype='real' name='[Sales]' role='measure' type='quantitative' />
<column caption='Region (group)' datatype='string' name='[Region (group)]'
        role='dimension' type='nominal'>
  <calculation class='categorical-bin' column='[Region]' new-bin='true'>
    <bin default-name='false' value='&quot;Group&quot;'>
      <value>&quot;East&quot;</value><value>&quot;West&quot;</value>
    </bin>
  </calculation>
</column>
<column caption='Double' datatype='real' name='[Calculation_1]' role='measure'
        type='quantitative'>
  <calculation class='tableau' formula='[Sales] * 2' />
</column>
"""

_SET = """
<group caption='{caption}' name='{name}' name-style='unqualified'
       user:ui-builder='filter-group'>
  <groupfilter function='member' level='[Product]' member='&quot;A&quot;' />
</group>
"""

_INSTANCES = {
    "region": "<column-instance column='[Region]' derivation='None'"
    " name='[none:Region:nk]' pivot='key' type='nominal' />",
    "product": "<column-instance column='[Product]' derivation='None'"
    " name='[none:Product:nk]' pivot='key' type='nominal' />",
    "sales": "<column-instance column='[Sales]' derivation='Sum'"
    " name='[sum:Sales:qk]' pivot='key' type='quantitative' />",
    "double": "<column-instance column='[Calculation_1]' derivation='User'"
    " name='[usr:Calculation_1:qk]' pivot='key' type='quantitative' />",
    "group": "<column-instance column='[Region (group)]' derivation='None'"
    " name='[none:Region (group):nk]' pivot='key' type='nominal' />",
    "set": "<column-instance column='[Top]' derivation='InOut'"
    " name='[io:Top:nk]' pivot='key' type='nominal' />",
}


def _workbook(
    hidden: str = "",
    sets: str = "",
    instances: tuple[str, ...] = (),
    rows: str = "",
    encodings: str = "",
) -> etree._Element:
    """Return a workbook with one datasource and one sheet 'S'.

    Args:
        hidden: The bracketed name of a column to mark hidden; "" for none.
        sets: XML of sets to add to the datasource.
        instances: Keys of _INSTANCES to put in the sheet's dependencies.
        rows: The text of the sheet's rows.
        encodings: XML inside the pane's <encodings>.
    """
    columns = _COLUMNS
    if hidden:
        columns = columns.replace(f"name='{hidden}'", f"hidden='true' name='{hidden}'")
    deps = "".join(_INSTANCES[key] for key in instances)
    xml = f"""
<workbook xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource caption='demo' name='{DS}'>{columns}{sets}</datasource>
  </datasources>
  <worksheets>
    <worksheet name='S'>
      <table>
        <view>
          <datasources><datasource caption='demo' name='{DS}' /></datasources>
          <datasource-dependencies datasource='{DS}'>{_COLUMNS}{deps}
          </datasource-dependencies>
        </view>
        <panes><pane><encodings>{encodings}</encodings></pane></panes>
        <rows>{rows}</rows>
        <cols />
      </table>
    </worksheet>
  </worksheets>
</workbook>"""
    return etree.fromstring(xml)


def _kinds(found: list[Finding]) -> list[str]:
    return [f.kind for f in found]


def test_hidden_field_on_a_shelf() -> None:
    root = _workbook(
        hidden="[Product]", instances=("product",), rows=f"[{DS}].[none:Product:nk]"
    )
    found = field_form_findings(root)
    assert [f.text for f in found] == [
        "worksheet 'S': [Product] is hidden but used on the sheet"
    ]
    assert line(found[0]).endswith("→ tableau_set_field_properties with hidden=false")


def test_hidden_field_on_a_shelf_and_in_an_encoding_is_found_once() -> None:
    root = _workbook(
        hidden="[Product]",
        instances=("product",),
        rows=f"[{DS}].[none:Product:nk]",
        encodings=f"<color column='[{DS}].[none:Product:nk]' />",
    )
    assert _kinds(field_form_findings(root)) == ["hidden-field"]


def test_hidden_field_named_directly() -> None:
    root = _workbook(hidden="[Region]", rows=f"[{DS}].[Region]")
    assert _kinds(field_form_findings(root)) == ["hidden-field"]


def test_hidden_measure_through_measure_values() -> None:
    root = _workbook(
        hidden="[Sales]",
        instances=("sales",),
        encodings=f"<text column='[{DS}].[Multiple Values]' />",
    )
    found = field_form_findings(root)
    assert [f.message for f in found] == ["[Sales] is hidden but used on the sheet"]


def test_hidden_measure_without_measure_values_in_the_dependencies_only() -> None:
    root = _workbook(hidden="[Sales]", instances=("sales",))
    assert field_form_findings(root) == []


def test_hidden_grouped_field_is_not_reported() -> None:
    # The group's source column sits only in the dependencies.
    root = _workbook(hidden="[Region]", rows=f"[{DS}].[Region (group)]")
    assert field_form_findings(root) == []


def test_hidden_field_through_a_calculation_is_not_reported() -> None:
    root = _workbook(
        hidden="[Sales]", instances=("double",), rows=f"[{DS}].[usr:Calculation_1:qk]"
    )
    assert field_form_findings(root) == []


def test_hidden_field_in_a_set_is_not_reported() -> None:
    root = _workbook(
        hidden="[Product]",
        sets=_SET.format(caption="Top", name="[Top]"),
        instances=("set",),
        rows=f"[{DS}].[io:Top:nk]",
    )
    assert field_form_findings(root) == []


def test_set_named_like_a_field() -> None:
    root = _workbook(sets=_SET.format(caption="Region", name="[Region]"))
    found = field_form_findings(root)
    assert [(f.kind, f.text) for f in found] == [
        ("set-name", "datasource 'demo': set [Region] has the name of a field")
    ]
    assert line(found[0]) == found[0].text


def test_set_named_unlike_every_column() -> None:
    root = _workbook(sets=_SET.format(caption="Top", name="[Top]"))
    assert field_form_findings(root) == []


def test_group_behind_a_column_instance() -> None:
    root = _workbook(instances=("group",), rows=f"[{DS}].[none:Region (group):nk]")
    found = field_form_findings(root)
    assert [(f.kind, f.text) for f in found] == [
        (
            "group-form",
            "worksheet 'S': group [Region (group)] is used as [none:Region (group):nk]",
        )
    ]
    assert line(found[0]) == found[0].text


def test_group_in_the_direct_form() -> None:
    root = _workbook(rows=f"[{DS}].[Region (group)]")
    assert field_form_findings(root) == []


def test_every_rule_runs_in_the_check() -> None:
    root = _workbook(
        hidden="[Product]",
        sets=_SET.format(caption="Region", name="[Region]"),
        instances=("product", "group"),
        rows=f"[{DS}].[none:Product:nk] / [{DS}].[none:Region (group):nk]",
    )
    kinds = _kinds(check_root(root))
    assert {"hidden-field", "set-name", "group-form"} <= set(kinds)
    assert [k for k in kinds if k in {"hidden-field", "set-name", "group-form"}] == [
        "hidden-field",
        "group-form",
        "set-name",
    ]
