"""Tests for the fields a formula may use, matching references and resolving formulas."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_fields import (
    _has_physical_fields,
    _known_fields,
    _match,
    _resolve_formula,
)

_USER_NS = "xmlns:user='http://www.tableausoftware.com/xml/user'"
_HINT = "A ] inside a name is written ]], e.g. [Size [cm]]]."
_TABLE = "[__tableau_internal_object_id__].[demo.csv_X]"

_RAW_COLUMNS = (
    "<columns>"
    "<column datatype='real' name='Amount' ordinal='0' />"
    "<column datatype='string' name='Region' ordinal='1' />"
    "</columns>"
)

# Like the sample: each raw column in <connection> and <object-graph>, with <local-name>s.
_SALES = f"""
<datasource caption='Sales' name='federated.sales'>
  <connection class='federated'>
    <relation name='demo.csv' type='table'>{_RAW_COLUMNS}</relation>
    <metadata-records>
      <metadata-record class='column'><local-name>[Amount]</local-name></metadata-record>
      <metadata-record class='column'><local-name>[Region]</local-name></metadata-record>
    </metadata-records>
  </connection>
  <column caption='demo.csv' datatype='table' name='{_TABLE}' role='measure'
          type='quantitative' />
  <column caption='Amount incl. VAT' datatype='real' name='[Calculation_Amount_incl__VAT]'
          role='measure' type='quantitative'>
    <calculation class='tableau' formula='[Amount] * 1.19' />
  </column>
  <datasource-dependencies datasource='Parameters'>
    <column caption='Copy' datatype='real' name='[Copy Only]' role='measure'
            type='quantitative' />
  </datasource-dependencies>
  <object-graph><objects><object caption='demo.csv' id='demo.csv_X'>
    <properties context=''><relation name='demo.csv' type='table'>{_RAW_COLUMNS}</relation>
    </properties>
  </object></objects></object-graph>
</datasource>
"""

_PARAMETERS = """
<datasource hasconnection='false' inline='true' name='Parameters'>
  <column caption='Rate' datatype='real' name='[Parameter 1]' param-domain-type='any'
          role='measure' type='quantitative' value='0.19'>
    <calculation class='tableau' formula='0.19' />
  </column>
</datasource>
"""

_TARGETS = """
<datasource caption='Targets' name='federated.targets'>
  <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure'
          type='quantitative'><calculation class='tableau' formula='1000' /></column>
  <column datatype='real' name='[Target]' role='measure' type='quantitative' />
</datasource>
"""

_PUBLISHED = """
<datasource caption='Published' name='sqlproxy.pub'>
  <connection class='sqlproxy' />
  <column caption='Profit Ratio' datatype='real' name='[Calculation_9]' role='measure'
          type='quantitative'><calculation class='tableau' formula='1' /></column>
</datasource>
"""


def _workbook(*datasources: str) -> etree._Element:
    body = "".join(datasources or (_PARAMETERS, _SALES, _TARGETS, _PUBLISHED))
    return etree.fromstring(
        f"<workbook {_USER_NS}><datasources>{body}</datasources></workbook>"
    )


def _ds(root: etree._Element, name: str) -> etree._Element:
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None
    return found


def _sales_with(extra: str) -> tuple[etree._Element, etree._Element]:
    """A workbook whose Sales datasource also holds ``extra`` as direct children."""
    sales = _SALES.replace(
        "<datasource-dependencies", extra + "<datasource-dependencies"
    )
    root = _workbook(_PARAMETERS, sales, _TARGETS, _PUBLISHED)
    return root, _ds(root, "federated.sales")


def _calc(caption: str, name: str) -> str:
    return (
        f"<column caption='{caption}' datatype='real' name='{name}' role='measure' "
        "type='quantitative'><calculation class='tableau' formula='1' /></column>"
    )


def _set(caption: str, name: str) -> str:
    return (
        f"<group caption='{caption}' name='{name}' name-style='unqualified' "
        "user:ui-builder='filter-group'>"
        "<groupfilter function='member' level='[Region]' member='&quot;East&quot;' />"
        "</group>"
    )


def _resolve(formula: str, root: etree._Element | None = None) -> str:
    root = _workbook() if root is None else root
    text, warnings = _resolve_formula(root, _ds(root, "federated.sales"), formula)
    assert warnings == []
    return text


def _error(formula: str, root: etree._Element | None = None) -> str:
    root = _workbook() if root is None else root
    with pytest.raises(ToolFailure) as exc:
        _resolve_formula(root, _ds(root, "federated.sales"), formula)
    return str(exc.value)


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("[Amount incl. VAT] > 1000", "[Calculation_Amount_incl__VAT] > 1000"),
        (
            "[Calculation_Amount_incl__VAT] > 1000",
            "[Calculation_Amount_incl__VAT] > 1000",
        ),
        ("[amount incl. vat]", "[Calculation_Amount_incl__VAT]"),
        ("[calculation_amount_incl__vat]", "[Calculation_Amount_incl__VAT]"),
        ("SUM([Amount]) / COUNT([region])", "SUM([Amount]) / COUNT([Region])"),
    ],
)
def test_resolve_formula_by_caption_or_internal_name(
    formula: str, expected: str
) -> None:
    assert _resolve(formula) == expected


def test_caption_and_internal_name_that_differ_only_in_case() -> None:
    root, _ = _sales_with(_calc("Profit", "[Sales]") + _calc("sales", "[Calc_1]"))
    assert _resolve("[sales]", root) == "[Calc_1]"
    assert _resolve("[Sales]", root) == "[Sales]"


def test_set_and_calculated_field_with_the_same_caption_are_both_reachable() -> None:
    root, _ = _sales_with(_set("C1", "[C1]") + _calc("C1", "[Calculation_1]"))
    assert _resolve("[C1]", root) == "[C1]"
    assert _resolve("[Calculation_1]", root) == "[Calculation_1]"


def test_raw_field_and_table_calculation_with_the_same_name_are_both_reachable() -> (
    None
):
    root, _ = _sales_with(_calc("Amount", "[Calculation_Amount]"))
    assert _resolve("[Amount]", root) == "[Amount]"
    assert _resolve("[Calculation_Amount]", root) == "[Calculation_Amount]"


def test_ambiguous_reference_lists_internal_names() -> None:
    root, _ = _sales_with(
        _calc("C1", "[Calculation_1]") + _calc("C1", "[Calculation_2]")
    )
    assert _error("[C1] + 1", root) == (
        "[C1] matches several fields: [Calculation_1], [Calculation_2]. "
        "Use the internal name."
    )


def test_raw_column_twice_and_local_name_is_one_field() -> None:
    root = _workbook()
    names = [f.name for f in _known_fields(_ds(root, "federated.sales"))]
    assert names.count("[Amount]") == 1
    assert names.count("[Region]") == 1
    assert _resolve("[Amount]", root) == "[Amount]"


def test_dependency_copies_are_not_own_fields() -> None:
    root = _workbook()
    names = [f.name for f in _known_fields(_ds(root, "federated.sales"))]
    assert "[Copy Only]" not in names
    assert _error("[Copy Only]", root).startswith(
        "Unknown field [Copy Only] in datasource 'Sales'."
    )


def test_match_levels_stop_at_the_first_hit() -> None:
    root, sales = _sales_with(_calc("[Amount]", "[Calculation_3]"))
    fields = _known_fields(sales)
    assert [f.name for f in _match(fields, "[[Amount]]]")] == ["[Calculation_3]"]
    assert _match(fields, "[nothing]") == []
    assert _resolve("[[Amount]]]", root) == "[Calculation_3]"


def test_caption_with_closing_bracket() -> None:
    root, _ = _sales_with(_calc("Size [cm]", "[Calculation_Size]"))
    assert _resolve("[Size [cm]]] * 2", root) == "[Calculation_Size] * 2"


def test_table_object_by_caption_and_by_two_part_name() -> None:
    assert _resolve("COUNT([demo.csv])") == f"COUNT({_TABLE})"
    assert _resolve(f"COUNT({_TABLE})") == f"COUNT({_TABLE})"


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("[Targets].[Goal]", "[federated.targets].[Calculation_2]"),
        ("[federated.targets].[Calculation_2]", "[federated.targets].[Calculation_2]"),
        ("[Targets].[Target]", "[federated.targets].[Target]"),
        ("[Sales].[Amount]", "[Amount]"),
        ("[federated.sales].[Amount incl. VAT]", "[Calculation_Amount_incl__VAT]"),
        ("[Parameters].[Rate]", "[Parameters].[Parameter 1]"),
        ("[Parameters].[Parameter 1]", "[Parameters].[Parameter 1]"),
    ],
)
def test_reference_to_a_datasource(formula: str, expected: str) -> None:
    assert _resolve(formula) == expected


def test_unknown_datasource() -> None:
    assert _error("[nope].[Amount]") == "Unknown datasource [nope] in [nope].[Amount]."


def test_bare_parameter_name_is_an_error() -> None:
    assert (
        _error("[Amount] * [Rate]")
        == "[Rate] is a parameter: write [Parameters].[Rate]."
    )


def test_unknown_parameter_lists_similar_parameters() -> None:
    assert _error("[Parameters].[Rates]") == (
        "Unknown field [Rates] in datasource 'Parameters'. Similar fields: [Rate]."
    )


def test_unknown_field_lists_similar_fields() -> None:
    assert _error("[Regoin] + 1") == (
        "Unknown field [Regoin] in datasource 'Sales'. Similar fields: [Region]."
    )


def test_unknown_field_without_similar_fields() -> None:
    assert _error("[Revenue] * 2") == "Unknown field [Revenue] in datasource 'Sales'."


def test_number_of_records_suggests_the_row_count() -> None:
    assert _error("SUM([Number of Records])") == (
        "Unknown field [Number of Records] in datasource 'Sales'. "
        "For the number of rows write COUNT([demo.csv])."
    )


def test_number_of_records_is_accepted_when_the_column_exists() -> None:
    root, _ = _sales_with(_calc("Number of Records", "[Number of Records]"))
    assert _resolve("SUM([Number of Records])", root) == "SUM([Number of Records])"


def test_unescaped_bracket_reads_as_one_unknown_name_with_hint() -> None:
    root, _ = _sales_with(_calc("Size [cm]", "[Calculation_Size]"))
    assert _error("[Size [cm]] + [Amount]", root) == (
        "Unknown field [Size [cm]] + [Amount] in datasource 'Sales'. "
        f"Similar fields: [Size [cm]]]. {_HINT}"
    )


def test_set_stored_with_unmatched_brackets_is_refused() -> None:
    root, _ = _sales_with(_set("Top [x]", "[Top [x]]"))
    assert _error("[Top [x]]]", root) == (
        "Field 'Top [x]' is stored as [Top [x]], which has unmatched brackets; "
        "it can't be used in a formula."
    )


def test_datasource_without_physical_fields_keeps_unknown_references() -> None:
    root = _workbook()
    text, warnings = _resolve_formula(
        root, _ds(root, "sqlproxy.pub"), "[Profit Ratio] + [Sales] - [Sales]"
    )
    assert text == "[Calculation_9] + [Sales] - [Sales]"
    assert warnings == [
        "Not checked, because their datasource lists no fields: [Sales]. "
        "They are written as given."
    ]


def test_cross_datasource_reference_to_a_datasource_without_physical_fields() -> None:
    root = _workbook()
    text, warnings = _resolve_formula(
        root, _ds(root, "federated.sales"), "[Amount incl. VAT] + [Published].[X]"
    )
    assert text == "[Calculation_Amount_incl__VAT] + [Published].[X]"
    assert warnings == [
        "Not checked, because their datasource lists no fields: [Published].[X]. "
        "They are written as given."
    ]


def test_cross_datasource_known_field_is_rewritten() -> None:
    assert _resolve("[Published].[Profit Ratio]") == "[sqlproxy.pub].[Calculation_9]"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("federated.sales", True),
        ("federated.targets", True),
        ("sqlproxy.pub", False),
        ("Parameters", False),
    ],
)
def test_has_physical_fields(name: str, expected: bool) -> None:
    assert _has_physical_fields(_ds(_workbook(), name)) is expected


def test_table_object_alone_is_no_physical_field() -> None:
    root = _workbook(
        f"<datasource name='t'><column caption='x' datatype='table' name='{_TABLE}' "
        "role='measure' type='quantitative' /></datasource>"
    )
    assert _has_physical_fields(_ds(root, "t")) is False


def test_strings_comments_and_line_breaks_stay_unchanged() -> None:
    formula = (
        "IF [Amount incl. VAT] > 1 // [Nope]\r\n"
        "THEN '[Nope]' ELSE \"[x]\" END /* [y]\n*/"
    )
    assert _resolve(formula) == (
        "IF [Calculation_Amount_incl__VAT] > 1 // [Nope]\r\n"
        "THEN '[Nope]' ELSE \"[x]\" END /* [y]\n*/"
    )


def test_unclosed_bracket_is_an_error() -> None:
    assert _error("SUM([Amount") == (
        f"Unclosed bracket at position 5 of the formula. {_HINT}"
    )
