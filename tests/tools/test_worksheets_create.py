"""tableau_create_worksheet: the title helper, the mark-type and datasource checks.

tableau_duplicate_worksheet: the copy gets its own uuid; an unknown source fails.
Both: the new sheet is visible unless ``hidden`` is given.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, COPIES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    tableau_describe_workbook,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    DuplicateWorksheetInput,
    tableau_create_worksheet,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path


def test_title_tags_become_run_attributes(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateWorksheetInput.model_validate(
        {
            "filepath": str(path),
            "worksheet_name": "Titled",
            "rows": ["Amount"],
            "title": "<b>T</b>",
        }
    )
    reply = asyncio.run(tableau_create_worksheet(params))
    assert "Created worksheet" in reply, reply

    root = state.context.workbooks[_check_path(str(path))].getroot()
    ws = next(w for w in root.iter("worksheet") if w.get("name") == "Titled")
    assert ws[0].tag == "layout-options"
    runs = ws.findall("layout-options/title/formatted-text/run")
    assert [(r.get("bold"), r.text) for r in runs] == [("true", "T")]


def test_unknown_mark_type_is_an_error_and_adds_nothing(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "New", "mark_type": "Blob"}
    )
    with pytest.raises(ToolFailure, match="^Invalid mark type 'Blob'"):
        asyncio.run(tableau_create_worksheet(params))

    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert all(w.get("name") != "New" for w in root.iter("worksheet"))


@pytest.mark.parametrize(
    ("datasource", "match"),
    [
        (
            None,
            r"^Multiple datasources\. Please specify datasource_name\. Available: "
            r"Sales \(federated\.sales\), Targets \(federated\.targets\)$",
        ),
        (
            "Nope",
            r"^Datasource not found\. Available: "
            r"Sales \(federated\.sales\), Targets \(federated\.targets\)$",
        ),
    ],
    ids=["several_unnamed", "unknown_name"],
)
def test_datasource_choice_failure_is_an_error_and_adds_nothing(
    write_twb: Callable[[str], Path], datasource: str | None, match: str
) -> None:
    path = write_twb(COPIES_TWB)
    args = {"filepath": str(path), "worksheet_name": "New", "rows": ["Amount"]}
    if datasource is not None:
        args["datasource_name"] = datasource
    params = CreateWorksheetInput.model_validate(args)
    with pytest.raises(ToolFailure, match=match):
        asyncio.run(tableau_create_worksheet(params))

    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert all(w.get("name") != "New" for w in root.iter("worksheet"))


def test_datasource_named_by_caption_is_used(
    write_twb: Callable[[str], Path],
) -> None:
    path = write_twb(COPIES_TWB)
    params = CreateWorksheetInput.model_validate(
        {
            "filepath": str(path),
            "worksheet_name": "New",
            "datasource_name": "Targets",
            "rows": ["Target"],
        }
    )
    asyncio.run(tableau_create_worksheet(params))
    root = state.context.workbooks[_check_path(str(path))].getroot()
    ws = next(w for w in root.iter("worksheet") if w.get("name") == "New")
    deps = ws.findall("table/view/datasource-dependencies")
    assert [d.get("datasource") for d in deps] == ["federated.targets"]


def test_duplicate_of_unknown_worksheet_is_an_error(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = DuplicateWorksheetInput.model_validate(
        {"filepath": str(path), "source_worksheet": "Nope", "new_name": "Copy"}
    )
    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found.\nAvailable: Sheet 1$"
    ):
        asyncio.run(tableau_duplicate_worksheet(params))


def test_gantt_bar_writes_the_schema_mark_class(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "New", "mark_type": "gantt bar"}
    )
    reply = asyncio.run(tableau_create_worksheet(params))
    assert reply == "Created worksheet 'New'."
    mark = _new_pane(path).find("mark")
    assert mark is not None
    assert mark.get("class") == "GanttBar"


def test_measure_filter_notes_are_a_normal_reply(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateWorksheetInput.model_validate(
        {
            "filepath": str(path),
            "worksheet_name": "Grid",
            "measure_filter": ["Amount"],
            "label": "Region",
            "mark_type": "Bar",
        }
    )
    reply = asyncio.run(tableau_create_worksheet(params))

    assert reply == (
        "Created worksheet 'Grid'. measure_filter replaced mark type 'Bar' with Text."
        " measure_filter replaced label 'Region' with [Multiple Values]."
    )


def test_duplicate_gets_its_own_uuids(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = DuplicateWorksheetInput.model_validate(
        {"filepath": str(path), "source_worksheet": "Sheet 1", "new_name": "Copy"}
    )
    asyncio.run(tableau_duplicate_worksheet(params))

    root = state.context.workbooks[_check_path(str(path))].getroot()

    for tag in ("worksheet", "window"):
        uuids = {
            e.get("name"): sid.get("uuid")
            for e in root.iter(tag)
            for sid in e.findall("simple-id")
        }
        assert uuids["Sheet 1"] and uuids["Copy"], (tag, uuids)
        assert uuids["Sheet 1"] != uuids["Copy"], tag


def _sheet_window(path: Path, name: str) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return next(
        w
        for w in root.findall("./windows/window[@class='worksheet']")
        if w.get("name") == name
    )


def _create(path: Path, **args: Any) -> str:
    params = CreateWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "New", "rows": ["Amount"], **args}
    )
    reply: str = asyncio.run(tableau_create_worksheet(params))
    return reply


def _new_pane(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    ws = next(w for w in root.iter("worksheet") if w.get("name") == "New")
    pane = ws.find("table/panes/pane")
    assert pane is not None
    return pane


def _mark_formats(pane: etree._Element) -> list[tuple[str | None, str | None]]:
    return [
        (f.get("attr"), f.get("value"))
        for f in pane.findall("style/style-rule[@element='mark']/format")
    ]


@pytest.mark.parametrize("mark_type", ["Bar", "Line"])
def test_create_with_label_shows_mark_labels(
    sheet_workbook: Callable[..., Path], mark_type: str
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, mark_type=mark_type, label="Amount")
    assert "Created worksheet" in reply, reply

    pane = _new_pane(path)
    assert pane[-1].tag == "style"
    assert _mark_formats(pane) == [("mark-labels-show", "true")]


def test_create_without_label_writes_no_pane_style(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, mark_type="Bar")
    assert "Created worksheet" in reply, reply

    assert _new_pane(path).find("style") is None


def test_create_with_measure_filter_shows_mark_labels(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, rows=[], measure_filter=["Amount"])
    assert "Created worksheet" in reply, reply

    pane = _new_pane(path)
    texts = pane.findall("encodings/text")
    assert len(texts) == 1
    assert texts[0].get("column", "").endswith("[Multiple Values]")
    assert _mark_formats(pane) == [("mark-labels-show", "true")]


@pytest.mark.parametrize(
    ("mark_args", "note"),
    [
        ({}, False),
        ({"mark_type": "Automatic"}, False),
        ({"mark_type": "Text"}, False),
        ({"mark_type": "Square"}, True),
        ({"mark_type": "Bar"}, True),
    ],
    ids=["not_passed", "automatic", "text", "square", "bar"],
)
def test_measure_filter_writes_text_mark(
    sheet_workbook: Callable[..., Path], mark_args: dict[str, str], note: bool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path, rows=[], measure_filter=["Amount"], **mark_args)
    assert "Created worksheet" in reply, reply

    mark = _new_pane(path).find("mark")
    assert mark is not None
    assert mark.get("class") == "Text"
    if note:
        assert (
            f"measure_filter replaced mark type '{mark_args['mark_type']}'"
            " with Text." in reply
        )
    else:
        assert "replaced mark type" not in reply


def _size_encodings(path: Path) -> list[tuple[str, str | None]]:
    encodings = _new_pane(path).find("encodings")
    assert encodings is not None
    return [
        (e.tag, e.get("column")) for e in encodings if e.tag in ("size", "wedge-size")
    ]


@pytest.mark.parametrize(
    ("size", "instance"),
    [("Amount", "sum:Amount:qk"), ("cnt:Region:qk", "cnt:Region:qk")],
    ids=["measure", "count_of_dimension"],
)
def test_pie_size_of_an_aggregation_is_the_angle(
    write_twb: Callable[[str], Path], size: str, instance: str
) -> None:
    """Tableau draws a pie's slices only from <wedge-size>, never from <size>."""
    path = write_twb(BASE_TWB)
    reply = _create(path, rows=[], mark_type="Pie", color="Region", size=size)

    assert reply == f"Created worksheet 'New'. Pie: size '{size}' is the angle."
    assert _size_encodings(path) == [("wedge-size", f"[federated.sales].[{instance}]")]


@pytest.mark.parametrize(
    ("size", "instance"),
    [("Region", "none:Region:nk"), ("tdy:Order Date:qk", "tdy:Order Date:qk")],
    ids=["dimension", "continuous_date"],
)
def test_pie_size_of_a_dimension_stays_size(
    write_twb: Callable[[str], Path], size: str, instance: str
) -> None:
    """A dimension, also a continuous date, is not an angle."""
    path = write_twb(BASE_TWB)
    reply = _create(path, rows=[], mark_type="Pie", size=size)

    assert "is the angle" not in reply
    assert _size_encodings(path) == [("size", f"[federated.sales].[{instance}]")]


def test_measure_filter_on_a_pie_keeps_size(write_twb: Callable[[str], Path]) -> None:
    """measure_filter makes the mark Text, so the size stays a size."""
    path = write_twb(BASE_TWB)
    reply = _create(
        path, rows=[], mark_type="Pie", size="Amount", measure_filter=["Amount"]
    )

    assert "is the angle" not in reply
    mark = _new_pane(path).find("mark")
    assert mark is not None
    assert mark.get("class") == "Text"
    assert [tag for tag, _ in _size_encodings(path)] == ["size"]


def _duplicate(path: Path, **args: Any) -> str:
    params = DuplicateWorksheetInput.model_validate(
        {
            "filepath": str(path),
            "source_worksheet": "Sheet 1",
            "new_name": "Copy",
            **args,
        }
    )
    reply: str = asyncio.run(tableau_duplicate_worksheet(params))
    return reply


def test_create_is_visible_by_default(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _create(path)
    assert "Created worksheet" in reply, reply
    assert "Hidden" not in reply
    assert _sheet_window(path, "New").get("hidden") is None


def test_create_hidden(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, hidden=True)
    assert _sheet_window(path, "New").get("hidden") == "true"


def test_duplicate_of_hidden_source_is_visible(
    write_twb: Callable[[str], Path],
) -> None:
    path = write_twb(BASE_TWB)
    _duplicate(path)
    assert _sheet_window(path, "Sheet 1").get("hidden") == "true"
    assert _sheet_window(path, "Copy").get("hidden") is None


def test_duplicate_hidden(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _duplicate(path, hidden=True)
    assert _sheet_window(path, "Copy").get("hidden") == "true"


def _list_line(path: Path, name: str) -> str:
    params = DescribeWorkbookInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_describe_workbook(params))
    return next(line for line in reply.splitlines() if line.startswith(f"{name}"))


def test_created_sheets_are_listed_hidden_or_visible(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _create(path, hidden=True)
    assert _list_line(path, "New").startswith("New (hidden): ")
    _create(path, worksheet_name="Shown")
    assert _list_line(path, "Shown").startswith("Shown: ")


def test_duplicated_sheets_are_listed_hidden_or_visible(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    _duplicate(path, hidden=True)
    assert _list_line(path, "Copy").startswith("Copy (hidden): ")
    _duplicate(path, new_name="Shown")
    assert _list_line(path, "Shown").startswith("Shown: ")
