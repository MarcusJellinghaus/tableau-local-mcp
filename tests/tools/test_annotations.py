"""Reference lines, annotations, totals: schema-valid, unique ids, or an error and no change."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.annotations import (
    AddAnnotationInput,
    AddReferenceLineInput,
    AddTotalsInput,
    RemoveAnnotationInput,
    RemoveReferenceLineInput,
    add_annotation,
    add_reference_line,
    add_totals,
    remove_annotation,
    remove_reference_line,
)
from tableau_local_mcp.workbook_io import _check_path

AMOUNT = "[federated.sales].[sum:Amount:qk]"


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns."""
    return sheet_workbook(["Amount"], ["Region"])


def _add(path: Path, **kwargs: Any) -> str:
    params = AddReferenceLineInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Sheet 1",
            "axis_field": "Amount",
            **kwargs,
        }
    )
    reply: str = asyncio.run(add_reference_line(params))
    return reply


def _remove(path: Path, reference_line_id: str | None = None) -> str:
    params = RemoveReferenceLineInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Sheet 1",
            "reference_line_id": reference_line_id,
            "remove_all": reference_line_id is None,
        }
    )
    reply: str = asyncio.run(remove_reference_line(params))
    return reply


def _ws(path: Path) -> etree._Element:
    ws = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find(".//worksheet[@name='Sheet 1']")
    )
    assert ws is not None
    return ws


def _table(path: Path) -> etree._Element:
    table = _ws(path).find("table")
    assert table is not None
    return table


def _dump(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))].getroot())


def _lines(path: Path) -> list[etree._Element]:
    return list(_ws(path).iter("reference-line"))


def _refline_formats(path: Path) -> list[etree._Element]:
    return _table(path).findall("style/style-rule[@element='refline']/format")


def test_average_line_goes_into_the_pane_after_encodings(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    reply = _add(workbook)
    assert schema_errors(workbook) == []
    [line] = _lines(workbook)
    pane = line.getparent()
    assert pane is not None
    assert pane.tag == "pane"
    previous = line.getprevious()
    assert previous is not None
    assert previous.tag == "encodings"
    assert dict(line.items()) == {
        "id": "refline0",
        "axis-column": AMOUNT,
        "value-column": AMOUNT,
        "scope": "per-table",
        "label-type": "automatic",
        "z-order": "1",
        "formula": "average",
        "enable-instant-analytics": "true",
    }
    view = _table(workbook).find("view")
    assert view is not None
    assert view.find("reference-line") is None
    assert reply == "Added refline0 on 'Sheet 1'."


def test_custom_zero_is_a_constant_line(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _add(workbook, formula="custom", custom_value=0)
    [line] = _lines(workbook)
    assert line.get("formula") == "constant"
    assert line.get("value") == "0.0"
    assert schema_errors(workbook) == []


def test_custom_value_is_ignored_for_other_formulas(workbook: Path) -> None:
    _add(workbook, formula="median", custom_value=3)
    [line] = _lines(workbook)
    assert line.get("formula") == "median"
    assert line.get("value") is None


def test_colours_go_into_the_table_style(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _add(workbook, line_color="#ff0000", fill_above="#00ff00", fill_below="#0000ff")
    [line] = _lines(workbook)
    assert line.get("fill-above") == "true"
    assert line.get("fill-below") == "true"
    formats = {
        f.get("attr"): (f.get("id"), f.get("value")) for f in _refline_formats(workbook)
    }
    assert formats == {
        "stroke-color": ("refline0", "#ff0000"),
        "fill-above": ("refline0", "#00ff00"),
        "fill-below": ("refline0", "#0000ff"),
    }
    assert _ws(workbook).find("style") is None
    assert schema_errors(workbook) == []


def _remove_panes(path: Path) -> None:
    for pane in _table(path).findall(".//pane"):
        parent = pane.getparent()
        assert parent is not None
        parent.remove(pane)


@pytest.mark.parametrize(
    ("prepare", "kwargs"),
    [
        pytest.param(None, {"formula": "mode"}, id="unknown-formula"),
        pytest.param(None, {"formula": "custom"}, id="custom-without-value"),
        pytest.param(None, {"axis_field": "X"}, id="unknown-field"),
        pytest.param(_remove_panes, {}, id="no-pane"),
        pytest.param(None, {"scope": "table"}, id="unknown-scope"),
        pytest.param(None, {"label_type": "label"}, id="unknown-label-type"),
        pytest.param(None, {"line_color": "red"}, id="named-line-colour"),
        pytest.param(None, {"fill_above": "#ff00"}, id="short-fill-above"),
        pytest.param(None, {"fill_below": "blue"}, id="named-fill-below"),
    ],
)
def test_errors_change_nothing(
    workbook: Path,
    prepare: Callable[[Path], None] | None,
    kwargs: dict[str, Any],
) -> None:
    if prepare is not None:
        prepare(workbook)
    before = _dump(workbook)
    with pytest.raises(ToolFailure):
        _add(workbook, **{"line_color": "#ff0000", **kwargs})
    assert _dump(workbook) == before


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        pytest.param(
            {"scope": "table"},
            "Unknown scope 'table'. Use one of: per-cell, per-pane, per-table.",
            id="scope",
        ),
        pytest.param(
            {"label_type": "label"},
            "Unknown label_type 'label'. "
            "Use one of: automatic, computation, custom, none, value.",
            id="label-type",
        ),
        pytest.param(
            {"line_color": "red"},
            "Color 'red' must be #RRGGBB or #AARRGGBB, such as '#FF0000'.",
            id="colour",
        ),
    ],
)
def test_error_names_the_accepted_values(
    workbook: Path, kwargs: dict[str, Any], message: str
) -> None:
    with pytest.raises(ToolFailure) as caught:
        _add(workbook, **kwargs)
    assert str(caught.value) == message


def test_formula_with_a_control_character_is_refused(workbook: Path) -> None:
    before = _dump(workbook)
    with pytest.raises(ToolFailure, match=r"\\u0008"):
        _add(workbook, formula="average\b")
    assert _dump(workbook) == before


def test_remove_without_lines_fails(workbook: Path) -> None:
    with pytest.raises(
        ToolFailure, match=r"^No reference lines found to remove\. describe_workbook"
    ):
        _remove(workbook)


def test_remove_unknown_line_id_fails(workbook: Path) -> None:
    _add(workbook)
    before = _dump(workbook)
    with pytest.raises(
        ToolFailure, match=r"^No reference lines found to remove\. describe_workbook"
    ):
        _remove(workbook, "refline9")
    assert _dump(workbook) == before


def test_transparent_fill_is_accepted(
    workbook: Path, schema_errors: Callable[[Path], list[str]]
) -> None:
    _add(workbook, fill_above="#00000000")
    formats = [(f.get("attr"), f.get("value")) for f in _refline_formats(workbook)]
    assert formats == [("fill-above", "#00000000")]
    assert schema_errors(workbook) == []


def test_removed_id_is_reused_and_ids_stay_unique(workbook: Path) -> None:
    _add(workbook)
    _add(workbook)
    assert "Removed 1" in _remove(workbook, "refline0")
    _add(workbook)
    ids = [line.get("id", "") for line in _lines(workbook)]
    assert sorted(ids) == ["refline0", "refline1"]


def test_z_orders_stay_distinct_after_a_removal(workbook: Path) -> None:
    _add(workbook)
    _add(workbook)
    _remove(workbook, "refline0")
    _add(workbook)
    z_orders = [line.get("z-order") for line in _lines(workbook)]
    assert len(z_orders) == 2
    assert len(set(z_orders)) == 2


def test_remove_also_removes_the_line_formats(workbook: Path) -> None:
    _add(workbook, line_color="#ff0000")
    _remove(workbook, "refline0")
    assert _refline_formats(workbook) == []
    _add(workbook, line_color="#00ff00")
    formats = [
        (f.get("id"), f.get("value"))
        for f in _refline_formats(workbook)
        if f.get("attr") == "stroke-color"
    ]
    assert formats == [("refline0", "#00ff00")]


def test_remove_cleans_formats_left_in_the_worksheet_style(workbook: Path) -> None:
    _add(workbook)
    style = etree.SubElement(_ws(workbook), "style")
    rule = etree.SubElement(style, "style-rule", element="refline")
    etree.SubElement(rule, "format", attr="stroke-color", id="refline0", value="#f00")
    _remove(workbook, "refline0")
    assert _ws(workbook).findall(".//style-rule[@element='refline']/format") == []


def test_line_goes_into_the_pane_of_its_axis(workbook: Path) -> None:
    panes = _table(workbook).find("panes")
    assert panes is not None
    second = etree.SubElement(panes, "pane", id="1")
    second.set("y-axis-name", AMOUNT)
    etree.SubElement(second, "encodings")
    _add(workbook)
    [line] = _lines(workbook)
    pane = line.getparent()
    assert pane is not None
    assert pane.get("id") == "1"


REGION = "[federated.sales].[none:Region:nk]"
USER_NS = "http://www.tableausoftware.com/xml/user"


def _annotate(path: Path, **kwargs: Any) -> str:
    params = AddAnnotationInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Sheet 1",
            "text": "Peak",
            "rows_position": [200, 100],
            "columns_position": ["East"],
            **kwargs,
        }
    )
    reply: str = asyncio.run(add_annotation(params))
    return reply


def _region(tag: str, value: str, offset: int) -> str:
    return (
        f'<{tag} cell-offset="{offset}"><node-reference><fields><field>{REGION}'
        f'</field></fields><multibucket><bucket>"{value}"</bucket></multibucket>'
        f"</node-reference></{tag}>"
    )


def _amount(tag: str, value: str) -> str:
    return (
        f'<{tag} axis-value="{value}"><node-reference><axis>{AMOUNT}</axis>'
        f"</node-reference></{tag}>"
    )


def _corner(tag: str, x: str, y: str) -> str:
    return (
        f'<{tag}><visual-coordinate class="axis">{x}{y}<page-reference/>'
        f"</visual-coordinate></{tag}>"
    )


def _annotation(path: Path) -> etree._Element:
    [anno] = _table(path).findall("annotations/annotation")
    return anno


@pytest.mark.parametrize(
    ("columns_position", "right"),
    [
        pytest.param(["East"], "East", id="one-region"),
        pytest.param(["East", "West"], "West", id="two-regions"),
    ],
)
def test_annotation_corners_are_tied_to_the_shelves(
    workbook: Path,
    schema_errors: Callable[[Path], list[str]],
    columns_position: list[str],
    right: str,
) -> None:
    _annotate(workbook, columns_position=columns_position)
    anno = _annotation(workbook)
    assert dict(anno.items()) == {"class": "area", "id": "0"}
    assert [child.tag for child in anno] == [
        "formatted-text",
        "top-left",
        "bottom-right",
        "text",
    ]
    corners = "".join(etree.tostring(c, encoding="unicode") for c in list(anno)[1:3])
    # Serialising a sub-element repeats the namespaces the workbook root declares.
    corners = corners.replace(f' xmlns:user="{USER_NS}"', "")
    assert corners == _corner(
        "top-left", _region("x-coord", "East", 0), _amount("y-coord", "200.0")
    ) + _corner(
        "bottom-right", _region("x-coord", right, 1), _amount("y-coord", "100.0")
    )
    text = anno.find("text")
    assert text is not None
    assert dict(text.items()) == {"x": "0.5", "y": "0.5"}
    assert schema_errors(workbook) == []


@pytest.mark.parametrize(
    ("kwargs", "shelf", "field"),
    [
        pytest.param({"columns_position": None}, "Columns", "Region", id="no-columns"),
        pytest.param({"rows_position": None}, "Rows", "Amount", id="no-rows"),
    ],
)
def test_annotation_without_a_position_is_refused(
    workbook: Path, kwargs: dict[str, Any], shelf: str, field: str
) -> None:
    before = _dump(workbook)
    with pytest.raises(ToolFailure) as caught:
        _annotate(workbook, **kwargs)
    assert str(caught.value).startswith(f"{shelf} has '{field}'")
    assert _dump(workbook) == before


def test_annotation_on_a_sheet_without_fields_needs_no_position(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook([], [])
    reply = _annotate(path, rows_position=None, columns_position=None)
    assert reply == "Added annotation on 'Sheet 1'."
    assert [child.tag for child in _annotation(path)] == [
        "formatted-text",
        "top-left",
        "bottom-right",
        "text",
    ]


def test_annotation_on_a_text_value_says_where_it_shows(workbook: Path) -> None:
    assert _annotate(workbook) == (
        "Added annotation on 'Sheet 1'. "
        "It shows only where those values are on the sheet."
    )


def test_annotations_get_distinct_ids(workbook: Path) -> None:
    _annotate(workbook)
    _annotate(workbook)
    ids = [a.get("id") for a in _table(workbook).findall("annotations/annotation")]
    assert ids == ["0", "1"]


@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"annotation_type": "point"}, id="point"),
        pytest.param({"annotation_type": "mark"}, id="mark"),
        pytest.param({"font_color": "red"}, id="named-font-colour"),
    ],
)
def test_annotation_errors_change_nothing(
    workbook: Path, kwargs: dict[str, Any]
) -> None:
    _annotate(workbook)
    before = _dump(workbook)
    with pytest.raises(ToolFailure):
        _annotate(workbook, **kwargs)
    assert _dump(workbook) == before


def test_point_annotation_error_names_area(workbook: Path) -> None:
    with pytest.raises(ToolFailure) as caught:
        _annotate(workbook, annotation_type="point")
    assert str(caught.value) == (
        "Annotation type 'point' needs a target mark, which this tool can't "
        "set; use 'area'."
    )


def _remove_annotation(path: Path, text: str | None = None) -> str:
    params = RemoveAnnotationInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Sheet 1",
            "text": text,
            "remove_all": text is None,
        }
    )
    reply: str = asyncio.run(remove_annotation(params))
    return reply


def test_remove_annotation_removes_the_match(workbook: Path) -> None:
    _annotate(workbook)
    assert _remove_annotation(workbook, "peak") == (
        "Removed 1 annotation from 'Sheet 1'."
    )
    assert _table(workbook).find("annotations") is None


@pytest.mark.parametrize(
    ("annotate", "text"),
    [
        pytest.param(False, None, id="none-there"),
        pytest.param(True, "Valley", id="no-match"),
    ],
)
def test_remove_annotation_without_match_fails(
    workbook: Path, annotate: bool, text: str | None
) -> None:
    if annotate:
        _annotate(workbook)
    before = _dump(workbook)
    with pytest.raises(
        ToolFailure, match=r"^No matching annotations found\. Annotations on "
    ):
        _remove_annotation(workbook, text)
    assert _dump(workbook) == before


def _totals(path: Path, **kwargs: Any) -> str:
    params = AddTotalsInput.model_validate(
        {"file_path": str(path), "worksheet_name": "Sheet 1", **kwargs}
    )
    reply: str = asyncio.run(add_totals(params))
    return reply


def test_both_totals_false_leaves_no_subtotals(workbook: Path) -> None:
    _totals(workbook, row_grand_totals=True, column_grand_totals=True)
    _totals(workbook, row_grand_totals=False, column_grand_totals=False)
    table = _table(workbook)
    assert table.find("subtotals") is None
    for tag in ("rows", "cols"):
        shelf = table.find(tag)
        assert shelf is not None
        assert shelf.get("total") is None


def test_both_totals_false_without_totals_changes_nothing(workbook: Path) -> None:
    off = {"row_grand_totals": False, "column_grand_totals": False}
    _totals(workbook, row_grand_totals=True)
    _totals(workbook, **off)
    before = _dump(workbook)
    assert _totals(workbook, **off) == "No change: 'Sheet 1' has no grand totals."
    assert _dump(workbook) == before
