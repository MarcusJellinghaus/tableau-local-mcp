"""Tests for the fields a formula may use, matching references and resolving formulas."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_fields import (
    _check_new_field_name,
    _has_physical_fields,
    _known_fields,
    _match,
    _NewField,
    _prepare_new_field,
    _resolve_formula,
    _shown_formula,
    _unique_internal_name,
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
    error = _error("[nope].[Amount]")
    assert error.startswith("Unknown datasource [nope] in [nope].[Amount]. ")


def test_bare_parameter_name_is_an_error() -> None:
    assert (
        _error("[Amount] * [Rate]")
        == "[Rate] is a parameter: write [Parameters].[Rate]."
    )


def test_unknown_parameter_lists_similar_parameters() -> None:
    assert _error("[Parameters].[Rates]") == (
        "Unknown field [Rates] in datasource 'Parameters'. Similar fields: [Rate]. "
        "list_parameters shows the names."
    )


def test_unknown_field_lists_similar_fields() -> None:
    assert _error("[Regoin] + 1") == (
        "Unknown field [Regoin] in datasource 'Sales'. Similar fields: [Region]. "
        "list_fields shows the names."
    )


def test_unknown_field_without_similar_fields() -> None:
    assert _error("[Revenue] * 2") == (
        "Unknown field [Revenue] in datasource 'Sales'. list_fields shows the names."
    )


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
        f"Similar fields: [Size [cm]]]. list_fields shows the names. {_HINT}"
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


def test_datasource_without_physical_fields_refuses_a_bare_parameter_name() -> None:
    root = _workbook()
    with pytest.raises(ToolFailure) as exc:
        _resolve_formula(root, _ds(root, "sqlproxy.pub"), "[Profit Ratio] * [Rate]")
    assert str(exc.value) == "[Rate] is a parameter: write [Parameters].[Rate]."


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


def _shown(formula: str, root: etree._Element | None = None) -> str:
    root = _workbook() if root is None else root
    return _shown_formula(root, _ds(root, "federated.sales"), formula)


def test_shown_formula_uses_captions() -> None:
    assert (
        _shown("IF [Calculation_Amount_incl__VAT] > 1000 THEN 1 END")
        == "IF [Amount incl. VAT] > 1000 THEN 1 END"
    )


def test_shown_formula_keeps_names_without_caption_and_unknown_references() -> None:
    assert _shown("[Amount] + [Nope]") == "[Amount] + [Nope]"


def test_shown_formula_shows_the_table_object_by_caption() -> None:
    assert _shown(f"COUNT({_TABLE})") == "COUNT([demo.csv])"


def test_shown_formula_keeps_internal_name_of_an_ambiguous_caption() -> None:
    root, _ = _sales_with(
        _calc("C1", "[Calculation_1]") + _calc("C1", "[Calculation_2]")
    )
    formula = "[Calculation_1] + [Calculation_2]"
    assert _shown(formula, root) == formula


def test_shown_formula_keeps_internal_name_when_the_caption_leads_elsewhere() -> None:
    root, _ = _sales_with(_calc("Amount", "[Calculation_Amount]"))
    assert _shown("[Calculation_Amount] - [Amount]", root) == (
        "[Calculation_Amount] - [Amount]"
    )


def test_shown_formula_escapes_a_caption_with_closing_bracket() -> None:
    root, _ = _sales_with(_calc("Size [cm]", "[Calculation_Size]"))
    assert _shown("[Calculation_Size] * 2", root) == "[Size [cm]]] * 2"


def test_shown_formula_other_datasource_and_parameter() -> None:
    stored = (
        "[federated.targets].[Calculation_2] - [Parameters].[Parameter 1]"
        " + [federated.targets].[Target] + [sqlproxy.pub].[Calculation_9]"
    )
    assert _shown(stored) == (
        "[Targets].[Goal] - [Parameters].[Rate] + [Targets].[Target]"
        " + [Published].[Profit Ratio]"
    )


def test_shown_formula_leaves_strings_and_comments_unchanged() -> None:
    stored = (
        "// [Calculation_Amount_incl__VAT]\n"
        "'[Calculation_Amount_incl__VAT]' + [Calculation_Amount_incl__VAT]"
        ' /* [Calculation_Amount_incl__VAT] */ + "[Calculation_Amount_incl__VAT]"'
    )
    assert _shown(stored) == (
        "// [Calculation_Amount_incl__VAT]\n"
        "'[Calculation_Amount_incl__VAT]' + [Amount incl. VAT]"
        ' /* [Calculation_Amount_incl__VAT] */ + "[Calculation_Amount_incl__VAT]"'
    )


def test_shown_formula_of_an_unreadable_formula_is_unchanged() -> None:
    stored = "[Calculation_Amount_incl__VAT] + 'open"
    assert _shown(stored) == stored


def _add_column(ds: etree._Element, caption: str, name: str) -> None:
    ds.append(etree.fromstring(_calc(caption, name)))


def test_unique_internal_name_numbers_taken_names() -> None:
    _, sales = _sales_with("")
    names = []
    for display in ("Größe", "Grüße", "Gräße"):
        name = _unique_internal_name(sales, display)
        _add_column(sales, display, name)
        names.append(name)
    assert names == [
        "[Calculation_Gr__e]",
        "[Calculation_Gr__e_2]",
        "[Calculation_Gr__e_3]",
    ]


def test_unique_internal_name_after_a_name_with_other_signs() -> None:
    _, sales = _sales_with(_calc("A+B", "[Calculation_A_B]"))
    assert _unique_internal_name(sales, "A-B") == "[Calculation_A_B_2]"


def test_unique_internal_name_ignores_case() -> None:
    _, sales = _sales_with(_calc("x", "[calculation_x]"))
    assert _unique_internal_name(sales, "x") == "[Calculation_x_2]"


@pytest.mark.parametrize(
    "extra",
    [
        _set("S", "[Calculation_S]"),
        "<group caption='G' name='[Calculation_S]' />",
        "<metadata-records><metadata-record class='column'>"
        "<local-name>[Calculation_S]</local-name></metadata-record></metadata-records>",
    ],
)
def test_unique_internal_name_counts_groups_sets_and_local_names(extra: str) -> None:
    _, sales = _sales_with(extra)
    assert _unique_internal_name(sales, "S") == "[Calculation_S_2]"


def test_removed_field_name_is_free_again() -> None:
    _, sales = _sales_with(_calc("A", "[Calculation_A]"))
    assert _unique_internal_name(sales, "A") == "[Calculation_A_2]"
    column = sales.find("column[@name='[Calculation_A]']")
    assert column is not None
    sales.remove(column)
    assert _unique_internal_name(sales, "A") == "[Calculation_A]"


def _name_error(name: str, extra: str = "") -> str:
    _, sales = _sales_with(extra)
    with pytest.raises(ToolFailure) as exc:
        _check_new_field_name(sales, name, "Sales")
    return str(exc.value)


def _used(name: str, calculated: bool) -> str:
    end = " or change its formula with modify_calculated_field." if calculated else "."
    return (
        f"A field named '{name}' already exists in datasource 'Sales'. "
        f"Use a different name{end}"
    )


_GROUP = "<group caption='Regions' name='[Region (group)]' />"
_BIN = (
    "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
    "role='dimension' type='ordinal'><calculation class='bin' formula='[Amount]' "
    "peg='0' size-parameter='[Parameters].[Parameter 1]' /></column>"
)


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_name_is_refused(name: str) -> None:
    assert _name_error(name) == "A field name can't be blank."


def test_outer_spaces_are_removed() -> None:
    _, sales = _sales_with("")
    assert _check_new_field_name(sales, "  Margin  ", "Sales") == "Margin"


@pytest.mark.parametrize(
    ("name", "extra", "calculated"),
    [
        ("Amount", "", False),
        ("region", "", False),
        ("Amount incl. VAT", "", True),
        ("AMOUNT INCL. VAT", "", True),
        ("Calculation_Amount_incl__VAT", "", True),
        (" Top East ", _set("Top East", "[Set 1]"), False),
        ("Set 1", _set("Top East", "[Set 1]"), False),
        ("Regions", _GROUP, False),
        ("region (group)", _GROUP, False),
        ("amount (bin)", _BIN, False),
    ],
)
def test_used_name_is_refused(name: str, extra: str, calculated: bool) -> None:
    assert _name_error(name, extra) == _used(name.strip(), calculated)


@pytest.mark.parametrize("name", ["Copy", "Copy Only"])
def test_name_only_copied_in_datasource_dependencies_is_free(name: str) -> None:
    _, sales = _sales_with("")
    assert _check_new_field_name(sales, name, "Sales") == name


def test_prepare_new_field() -> None:
    root, sales = _sales_with(_calc("Margin", "[Calculation_Margin]"))
    new = _prepare_new_field(
        root, sales, "Sales", " margin 2 ", "[margin] * [Parameters].[Rate]"
    )
    assert new == _NewField(
        caption="margin 2",
        internal_name="[Calculation_margin_2]",
        formula="[Calculation_Margin] * [Parameters].[Parameter 1]",
        warnings=[],
    )


def test_prepare_new_field_returns_warnings() -> None:
    root = _workbook()
    new = _prepare_new_field(
        root, _ds(root, "sqlproxy.pub"), "Published", "Twice", "[Profit Ratio] * [X]"
    )
    assert new == _NewField(
        caption="Twice",
        internal_name="[Calculation_Twice]",
        formula="[Calculation_9] * [X]",
        warnings=[
            "Not checked, because their datasource lists no fields: [X]. "
            "They are written as given."
        ],
    )


@pytest.mark.parametrize(
    ("name", "formula", "message"),
    [
        ("Amount", "1", _used("Amount", calculated=False)),
        (
            "New",
            "[Revenue] * 2",
            "Unknown field [Revenue] in datasource 'Sales'. list_fields shows the names.",
        ),
        (
            "New",
            "SUM([Amount",
            f"Unclosed bracket at position 5 of the formula. {_HINT}",
        ),
    ],
)
def test_prepare_new_field_raises_before_any_change(
    name: str, formula: str, message: str
) -> None:
    root = _workbook()
    before = etree.tostring(root)
    with pytest.raises(ToolFailure) as exc:
        _prepare_new_field(root, _ds(root, "federated.sales"), "Sales", name, formula)
    assert str(exc.value) == message
    assert etree.tostring(root) == before
