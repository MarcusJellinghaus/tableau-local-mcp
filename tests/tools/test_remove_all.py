"""The five remove tools remove the one named, or all only with remove_all."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.tools import (
    annotations,
    filters_data_source,
    filters_worksheet,
    sorts,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SHEET: dict[str, Any] = {"worksheet_name": "Sheet 1"}


@dataclass(frozen=True)
class Remover:
    """A remove tool, how to give it two things to remove, and what it says."""

    tool: Callable[..., Any]
    model: type[BaseModel]
    sheet: dict[str, Any]
    name_input: str
    name: str
    add: Callable[..., Any]
    add_model: type[BaseModel]
    additions: tuple[dict[str, Any], ...]
    xpath: str
    listed: str
    nothing: str


_SHEET_1 = "//worksheet[@name='Sheet 1']"

REMOVERS = {
    "worksheet_filter": Remover(
        filters_worksheet.remove_worksheet_filter,
        filters_worksheet.RemoveWorksheetFilterInput,
        SHEET,
        "field_name",
        "Region",
        filters_worksheet.add_worksheet_filter,
        filters_worksheet.AddWorksheetFilterInput,
        (
            {**SHEET, "field_name": "Region", "values": ["East"]},
            {
                **SHEET,
                "field_name": "Amount",
                "filter_type": "quantitative",
                "mode": "min",
                "min_value": "0",
            },
        ),
        f"{_SHEET_1}//filter",
        "Filters on 'Sheet 1': Region, Amount.",
        "No matching filters found. list_filters shows the filters.",
    ),
    "datasource_filter": Remover(
        filters_data_source.remove_data_source_filter,
        filters_data_source.RemoveDataSourceFilterInput,
        {},
        "field_name",
        "Region",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        (
            {"field_name": "Region", "include_values": ["East"]},
            {"field_name": "Amount", "min_value": "0"},
        ),
        "/workbook/datasources/datasource/filter",
        "Filters of 'Sales': Region, Amount.",
        "No matching datasource filters found. list_filters shows the filters.",
    ),
    "sort": Remover(
        sorts.remove_sort,
        sorts.RemoveSortInput,
        SHEET,
        "field_name",
        "Region",
        sorts.add_sort,
        sorts.AddSortInput,
        (
            {**SHEET, "field_name": "Region"},
            {**SHEET, "field_name": "Order Date"},
        ),
        f"{_SHEET_1}/table/view/natural-sort",
        "Sorts on 'Sheet 1': Region, Order Date.",
        "No matching sorts found. describe_workbook with sheet_name shows the sorts.",
    ),
    "reference_line": Remover(
        annotations.remove_reference_line,
        annotations.RemoveReferenceLineInput,
        SHEET,
        "reference_line_id",
        "refline0",
        annotations.add_reference_line,
        annotations.AddReferenceLineInput,
        (
            {**SHEET, "axis_field": "Amount"},
            {**SHEET, "axis_field": "Amount", "formula": "median"},
        ),
        f"{_SHEET_1}//reference-line",
        "Reference lines on 'Sheet 1': refline0, refline1.",
        "No reference lines found to remove. "
        "describe_workbook with sheet_name shows the reference lines and their ids.",
    ),
    "annotation": Remover(
        annotations.remove_annotation,
        annotations.RemoveAnnotationInput,
        SHEET,
        "text",
        "peak",
        annotations.add_annotation,
        annotations.AddAnnotationInput,
        tuple(
            {
                **SHEET,
                "text": text,
                "rows_position": [1, 2],
                "columns_position": ["East"],
            }
            for text in ("The peak", "A low point")
        ),
        f"{_SHEET_1}//annotation",
        "Annotations on 'Sheet 1': 'The peak', 'A low point'.",
        "No matching annotations found. Annotations on 'Sheet 1': none.",
    ),
}


@pytest.fixture(params=list(REMOVERS))
def remover(request: pytest.FixtureRequest) -> Remover:
    return REMOVERS[request.param]


@pytest.fixture
def empty(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 with Amount on Rows and Region on Columns, nothing to remove."""
    return sheet_workbook(["Amount"], ["Region"])


@pytest.fixture
def path(empty: Path, remover: Remover, run_tool: RunTool) -> Path:
    """The workbook with two things for the remover to remove."""
    for addition in remover.additions:
        run_tool(remover.add, remover.add_model, file_path=str(empty), **addition)
    return empty


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _found(remover: Remover, path: Path) -> list[etree._Element]:
    return cast(list[etree._Element], _root(path).xpath(remover.xpath))


def _left(remover: Remover, path: Path) -> int:
    return len(_found(remover, path))


def _remove(remover: Remover, path: Path, run_tool: RunTool, **fields: Any) -> str:
    return run_tool(
        remover.tool, remover.model, file_path=str(path), **remover.sheet, **fields
    )


def _refused(remover: Remover, path: Path, run_tool: RunTool, **fields: Any) -> str:
    """Return the refusal of a call that must change nothing."""
    before = etree.tostring(_root(path))
    with pytest.raises(ToolFailure) as caught:
        _remove(remover, path, run_tool, **fields)
    assert etree.tostring(_root(path)) == before
    return str(caught.value)


def test_name_only_removes_that_one(
    remover: Remover, path: Path, run_tool: RunTool
) -> None:
    reply = _remove(remover, path, run_tool, **{remover.name_input: remover.name})

    assert reply.startswith("Removed 1 "), reply
    assert _left(remover, path) == 1


def test_remove_all_alone_removes_all(
    remover: Remover, path: Path, run_tool: RunTool
) -> None:
    reply = _remove(remover, path, run_tool, remove_all=True)

    assert reply.startswith("Removed 2 "), reply
    assert _left(remover, path) == 0


def test_name_with_remove_all_is_refused(
    remover: Remover, path: Path, run_tool: RunTool
) -> None:
    message = _refused(
        remover,
        path,
        run_tool,
        remove_all=True,
        **{remover.name_input: remover.name},
    )

    assert message == f"Give either {remover.name_input} or remove_all=true, not both."


@pytest.mark.parametrize("given", [None, "", " "], ids=["left-out", "empty", "space"])
def test_without_a_name_the_refusal_lists_what_exists(
    remover: Remover, path: Path, run_tool: RunTool, given: str | None
) -> None:
    fields = {} if given is None else {remover.name_input: given}

    message = _refused(remover, path, run_tool, **fields)

    assert message == f"Give {remover.name_input} or remove_all=true. {remover.listed}"


@pytest.mark.parametrize("remover", list(REMOVERS), indirect=True)
def test_nothing_there_is_an_error(
    remover: Remover, empty: Path, run_tool: RunTool
) -> None:
    run_tool(
        annotations.add_totals,
        annotations.AddTotalsInput,
        file_path=str(empty),
        row_grand_totals=True,
        **SHEET,
    )

    message = _refused(remover, empty, run_tool, remove_all=True)

    assert message == remover.nothing


def test_reference_line_without_an_id_needs_remove_all(
    empty: Path, run_tool: RunTool
) -> None:
    remover = REMOVERS["reference_line"]
    for addition in remover.additions:
        run_tool(remover.add, remover.add_model, file_path=str(empty), **addition)
    del _found(remover, empty)[0].attrib["id"]

    message = _refused(remover, empty, run_tool)

    assert message.endswith("refline1, 1 without an id (only removed with remove_all).")
    _remove(remover, empty, run_tool, remove_all=True)
    assert _left(remover, empty) == 0


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("Note 1 ", ["Note 10", "Margin"]),
        (" in ", ["Note 1 done", "Note 10", "Margin"]),
    ],
    ids=["trailing-space", "word"],
)
def test_annotation_text_keeps_its_outer_spaces(
    empty: Path, run_tool: RunTool, text: str, kept: list[str]
) -> None:
    remover = REMOVERS["annotation"]
    for note in ("Note 1 done", "Note 10", "Margin", "Point in May"):
        run_tool(
            remover.add,
            remover.add_model,
            file_path=str(empty),
            text=note,
            rows_position=[1, 2],
            columns_position=["East"],
            **SHEET,
        )

    _remove(remover, empty, run_tool, text=text)

    left = [
        "".join(run.text or "" for run in anno.iter("run"))
        for anno in _found(remover, empty)
    ]
    assert [note for note in left if note != "Point in May"] == kept
    assert ("Point in May" in left) == (text == "Note 1 ")
