"""Tests for the note corners in annotation_xml.

The schema and the file check accept wrong corners, so the tests compare exact XML.
"""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.annotation_xml import Position, _add_corners, _shelf_field

_DS_COLUMNS = (
    "<column caption='Product' datatype='string' name='[Product]' role='dimension' type='nominal'/>"
    "<column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative'/>"
    "<column caption='Quantity' datatype='integer' name='[Quantity]' role='measure' type='quantitative'/>"
    "<column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal'/>"
    "<column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal'/>"
    "<column caption='Ordered At' datatype='datetime' name='[Ordered At]' role='dimension' type='ordinal'/>"
    "<column caption='Is Big' datatype='boolean' name='[Is Big]' role='dimension' type='nominal'/>"
    "<column caption='Product Group' datatype='string' name='[Product (group)]' role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Product]'/></column>"
    "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' role='dimension' type='ordinal'>"
    "<calculation class='bin' formula='[Amount]' size='10'/></column>"
    "<group caption='Top Products' name='[Top Products]'/>"
    "<column caption='Region: East' datatype='string' name='[Region: East]' role='dimension' type='nominal'/>"
)

# The sheet's copy of Region says 'string' and the datasource's too; Quantity's copy
# says 'integer', which the lookup reads before the datasource.
_DEPS = (
    "<datasource-dependencies datasource='ds'>"
    "<column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal'/>"
    "<column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal'/>"
    "<column caption='Quantity' datatype='integer' name='[Quantity]' role='measure' type='quantitative'/>"
    "<column-instance column='[Quantity]' derivation='None' name='[none:Quantity:nk]' pivot='key' type='nominal'/>"
    "</datasource-dependencies>"
)


def _table(rows: str = "", cols: str = "") -> etree._Element:
    """A worksheet table in a workbook with datasource 'ds' and the given shelves."""
    root = etree.fromstring(
        "<workbook><datasources><datasource caption='Sales' name='ds'>"
        + _DS_COLUMNS
        + "</datasource></datasources><worksheets><worksheet name='S'><table><view>"
        + _DEPS
        + "</view>"
        + (f"<rows>{rows}</rows>" if rows else "<rows/>")
        + (f"<cols>{cols}</cols>" if cols else "<cols/>")
        + "</table></worksheet></worksheets></workbook>"
    )
    table = root.find("worksheets/worksheet/table")
    assert table is not None
    return table


def _corners(
    rows: str = "",
    cols: str = "",
    rows_position: Position | None = None,
    columns_position: Position | None = None,
) -> tuple[str, bool]:
    anno = etree.Element("annotation", {"class": "area"})
    text = _add_corners(anno, _table(rows, cols), rows_position, columns_position)
    return etree.tostring(anno, encoding="unicode"), text


def _text(tag: str, ref: str, value: str, offset: int) -> str:
    return (
        f'<{tag} cell-offset="{offset}"><node-reference><fields><field>{ref}</field>'
        f'</fields><multibucket><bucket>"{value}"</bucket></multibucket>'
        f"</node-reference></{tag}>"
    )


def _measure(tag: str, ref: str, value: str) -> str:
    return (
        f'<{tag} axis-value="{value}"><node-reference><axis>{ref}</axis>'
        f"</node-reference></{tag}>"
    )


def _empty(tag: str, offset: int) -> str:
    return f'<{tag} cell-offset="{offset}"><node-reference/></{tag}>'


def _anno(tl_x: str, tl_y: str, br_x: str, br_y: str) -> str:
    def corner(tag: str, x: str, y: str) -> str:
        return (
            f'<{tag}><visual-coordinate class="axis">{x}{y}<page-reference/>'
            f"</visual-coordinate></{tag}>"
        )

    return (
        '<annotation class="area">'
        + corner("top-left", tl_x, tl_y)
        + corner("bottom-right", br_x, br_y)
        + "</annotation>"
    )


PRODUCT = "[ds].[none:Product:nk]"
REGION = "[ds].[none:Region:nk]"
AMOUNT = "[ds].[sum:Amount:qk]"
QUANTITY = "[ds].[avg:Quantity:qk]"


def test_text_on_rows_one_value_spans_its_row() -> None:
    """One value: both corners on that row, offsets 0 and 1; empty Columns."""
    xml, text = _corners(rows=PRODUCT, rows_position=["Doohickey"])

    assert xml == _anno(
        _empty("x-coord", 0),
        _text("y-coord", PRODUCT, "Doohickey", 0),
        _empty("x-coord", 1),
        _text("y-coord", PRODUCT, "Doohickey", 1),
    )
    assert text is True


def test_text_on_rows_two_values_span_the_range() -> None:
    """Two values: the first at offset 0 top-left, the second at offset 1 bottom-right."""
    xml, _ = _corners(rows=PRODUCT, rows_position=["Doohickey", "Gizmo"])

    assert xml == _anno(
        _empty("x-coord", 0),
        _text("y-coord", PRODUCT, "Doohickey", 0),
        _empty("x-coord", 1),
        _text("y-coord", PRODUCT, "Gizmo", 1),
    )


@pytest.mark.parametrize("value", [2023.0, 2023], ids=["float", "int"])
def test_number_for_a_text_field_is_written_as_its_text(value: float) -> None:
    """A JSON number reaches the tool as a float; a whole one has no '.0' in the key."""
    xml, _ = _corners(rows=PRODUCT, rows_position=[value])

    assert xml == _anno(
        _empty("x-coord", 0),
        _text("y-coord", PRODUCT, "2023", 0),
        _empty("x-coord", 1),
        _text("y-coord", PRODUCT, "2023", 1),
    )


def test_text_field_with_a_colon_in_its_name() -> None:
    """A colon in the field name is part of the name, not a table calculation."""
    field = "[ds].[none:Region: East:nk]"
    assert _shelf_field(_table(rows=field), "rows") == ("text", field)

    xml, _ = _corners(rows=field, rows_position=["North"])
    assert xml == _anno(
        _empty("x-coord", 0),
        _text("y-coord", field, "North", 0),
        _empty("x-coord", 1),
        _text("y-coord", field, "North", 1),
    )


def test_text_on_columns() -> None:
    """A text field on Columns gives the x-coord; Rows empty."""
    xml, text = _corners(cols=PRODUCT, columns_position=["Gizmo"])

    assert xml == _anno(
        _text("x-coord", PRODUCT, "Gizmo", 0),
        _empty("y-coord", 0),
        _text("x-coord", PRODUCT, "Gizmo", 1),
        _empty("y-coord", 1),
    )
    assert text is True


def test_text_on_both_shelves() -> None:
    """A text table: text coordinates on both axes."""
    xml, _ = _corners(
        rows=PRODUCT,
        cols=REGION,
        rows_position=["Gizmo"],
        columns_position=["East", "West"],
    )

    assert xml == _anno(
        _text("x-coord", REGION, "East", 0),
        _text("y-coord", PRODUCT, "Gizmo", 0),
        _text("x-coord", REGION, "West", 1),
        _text("y-coord", PRODUCT, "Gizmo", 1),
    )


def test_measure_on_columns_with_text_on_rows() -> None:
    """Bars: on Columns the smaller number is top-left, whatever the order given."""
    xml, text = _corners(
        rows=PRODUCT,
        cols=AMOUNT,
        rows_position=["Gizmo"],
        columns_position=[500, 120],
    )

    assert xml == _anno(
        _measure("x-coord", AMOUNT, "120.0"),
        _text("y-coord", PRODUCT, "Gizmo", 0),
        _measure("x-coord", AMOUNT, "500.0"),
        _text("y-coord", PRODUCT, "Gizmo", 1),
    )
    assert text is True


def test_two_measures_scatter() -> None:
    """A scatter plot: both axes by number, no text value."""
    xml, text = _corners(
        rows=QUANTITY,
        cols=AMOUNT,
        rows_position=[1, 5],
        columns_position=[100, 200],
    )

    assert xml == _anno(
        _measure("x-coord", AMOUNT, "100.0"),
        _measure("y-coord", QUANTITY, "5.0"),
        _measure("x-coord", AMOUNT, "200.0"),
        _measure("y-coord", QUANTITY, "1.0"),
    )
    assert text is False


def test_measure_on_rows_larger_on_top() -> None:
    """On Rows the larger number is top-left; empty Columns."""
    xml, text = _corners(rows=AMOUNT, rows_position=[10, 90])

    assert xml == _anno(
        _empty("x-coord", 0),
        _measure("y-coord", AMOUNT, "90.0"),
        _empty("x-coord", 1),
        _measure("y-coord", AMOUNT, "10.0"),
    )
    assert text is False


def test_measure_given_as_text() -> None:
    """Numbers sent as text are read as numbers."""
    xml, _ = _corners(cols=AMOUNT, columns_position=["120", "80.5"])

    assert xml == _anno(
        _measure("x-coord", AMOUNT, "80.5"),
        _empty("y-coord", 0),
        _measure("x-coord", AMOUNT, "120.0"),
        _empty("y-coord", 1),
    )


def test_empty_shelves() -> None:
    """Both shelves empty: four empty coordinates."""
    xml, text = _corners()

    assert xml == _anno(
        _empty("x-coord", 0),
        _empty("y-coord", 0),
        _empty("x-coord", 1),
        _empty("y-coord", 1),
    )
    assert text is False


def test_shelf_field_classifies() -> None:
    """Empty, text and measure shelves."""
    table = _table(rows=PRODUCT, cols=AMOUNT)

    assert _shelf_field(table, "rows") == ("text", PRODUCT)
    assert _shelf_field(table, "cols") == ("measure", AMOUNT)
    assert _shelf_field(_table(), "rows") is None


@pytest.mark.parametrize(
    ("rows", "reason"),
    [
        (f"({PRODUCT} / {REGION})", "several fields"),
        (f"{PRODUCT} * {REGION}", "several fields"),
        ("[ds].[:Measure Names]", "Measure Names"),
        ("[ds].[Multiple Values]", "Measure Values"),
        ("[ds].[io:Top Products:nk]", "a set"),
        ("[ds].[Top Products]", "a set"),
        ("[ds].[Product (group)]", "a group"),
        ("[ds].[none:Amount (bin):ok]", "a bin"),
        ("[ds].[none:Order Date:ok]", "a date"),
        ("[ds].[yr:Order Date:ok]", "a date"),
        ("[ds].[tdy:Order Date:qk]", "a date"),
        ("[ds].[none:Ordered At:nk]", "a date"),
        ("[ds].[none:Quantity:nk]", "a number dimension"),
        ("[ds].[none:Is Big:nk]", "a yes/no dimension"),
        ("[ds].[Latitude (generated)]", "generated latitude or longitude"),
        ("[ds].[pcto:sum:Amount:qk:2]", "a table calculation"),
        ("[ds].[cum:sum:Amount:qk]", "a table calculation"),
        ("[ds].[none:Amount:qk]", "neither a text field nor an aggregated measure"),
    ],
)
def test_shelf_refusals_name_the_reason(rows: str, reason: str) -> None:
    """Each refused shelf names Rows and why the note can't be tied to it."""
    with pytest.raises(ToolFailure) as err:
        _shelf_field(_table(rows=rows), "rows")

    message = str(err.value)
    assert message.startswith("Rows has ")
    assert reason in message


def test_refusal_names_the_field_caption() -> None:
    """A refused field is named by its caption."""
    with pytest.raises(ToolFailure, match="'Product Group', a group"):
        _shelf_field(_table(cols="[ds].[Product (group)]"), "cols")


def test_missing_text_position_names_shelf_and_field() -> None:
    """A text field without a position: the message names Rows, the field and what to give."""
    with pytest.raises(ToolFailure) as err:
        _corners(rows=PRODUCT)

    assert str(err.value) == (
        "Rows has 'Product': give rows_position with one or two of its values."
    )


def test_missing_measure_position_names_shelf_and_field() -> None:
    """A measure without a position asks for two numbers of its axis."""
    with pytest.raises(ToolFailure) as err:
        _corners(cols=AMOUNT)

    assert str(err.value) == (
        "Columns has 'Amount': give columns_position with two numbers of its axis."
    )


def test_too_many_text_values_refused() -> None:
    """Three values for a text field are refused."""
    with pytest.raises(ToolFailure, match="one or two of its values"):
        _corners(rows=PRODUCT, rows_position=["a", "b", "c"])


def test_position_for_empty_shelf_refused() -> None:
    """A position for an empty shelf is refused."""
    with pytest.raises(ToolFailure) as err:
        _corners(rows=PRODUCT, rows_position=["a"], columns_position=["x"])

    assert str(err.value) == "Columns is empty: leave columns_position out."


def test_one_number_for_measure_refused() -> None:
    """A measure needs exactly two numbers."""
    with pytest.raises(ToolFailure, match="two numbers of its axis"):
        _corners(cols=AMOUNT, columns_position=[120])


def test_non_number_for_measure_refused() -> None:
    """A text that is no number is refused for a measure axis."""
    with pytest.raises(ToolFailure) as err:
        _corners(cols=AMOUNT, columns_position=["abc", 3])

    assert str(err.value) == (
        "columns_position for 'Amount' must be numbers of its axis, not 'abc'."
    )
