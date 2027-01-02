"""A "nothing there to act on" error names a next step."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from next_steps_helpers import RunTool, WriteTwb
from next_steps_helpers import refused as _refused
from pydantic import BaseModel
from sheet_name_clash import PLAIN_TWB

from tableau_local_mcp.tools.annotations import (
    AddAnnotationInput,
    RemoveAnnotationInput,
    RemoveReferenceLineInput,
    add_annotation,
    remove_annotation,
    remove_reference_line,
)
from tableau_local_mcp.tools.color_palette import (
    ModifyColorPaletteInput,
    modify_color_palette,
)
from tableau_local_mcp.tools.filters_data_source import (
    RemoveDataSourceFilterInput,
    remove_data_source_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    RemoveWorksheetFilterInput,
    remove_worksheet_filter,
)
from tableau_local_mcp.tools.mark_properties import (
    ModifyLegendInput,
    RemoveMarkPropertyInput,
    modify_legend,
    remove_mark_property,
)
from tableau_local_mcp.tools.parameters import AddParameterInput, add_parameter
from tableau_local_mcp.tools.sorts import RemoveSortInput, remove_sort
from tableau_local_mcp.tools.tooltips import ModifyTooltipInput, modify_tooltip
from tableau_local_mcp.tools.workbook_format import (
    ModifyWorkbookFormatInput,
    modify_workbook_format,
)

_SHEET_2 = {"worksheet_name": "Sheet 2", "remove_all": True}
_SHOWS = "describe_workbook with sheet_name shows the"


@pytest.mark.parametrize(
    ("tool", "model", "fields", "message"),
    [
        pytest.param(
            remove_worksheet_filter,
            RemoveWorksheetFilterInput,
            _SHEET_2,
            "No matching filters found. list_filters shows the filters.",
            id="worksheet-filter",
        ),
        pytest.param(
            remove_data_source_filter,
            RemoveDataSourceFilterInput,
            {"remove_all": True},
            "No matching datasource filters found. list_filters shows the filters.",
            id="datasource-filter",
        ),
        pytest.param(
            remove_sort,
            RemoveSortInput,
            _SHEET_2,
            f"No matching sorts found. {_SHOWS} sorts.",
            id="sort",
        ),
        pytest.param(
            remove_reference_line,
            RemoveReferenceLineInput,
            _SHEET_2,
            f"No reference lines found to remove. {_SHOWS} reference lines "
            "and their ids.",
            id="reference-line",
        ),
        pytest.param(
            remove_annotation,
            RemoveAnnotationInput,
            _SHEET_2,
            "No matching annotations found. Annotations on 'Sheet 2': none.",
            id="annotation",
        ),
    ],
)
def test_nothing_to_remove(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(message):
        run_tool(tool, model, file_path=str(path), **fields)


@pytest.mark.parametrize(
    ("tool", "model", "fields", "message"),
    [
        pytest.param(
            modify_legend,
            ModifyLegendInput,
            {"worksheet_name": "Sheet 2", "mark_property": "color"},
            "Worksheet 'Sheet 2' has no field on color. "
            "Add one with add_mark_property.",
            id="legend",
        ),
        pytest.param(
            modify_color_palette,
            ModifyColorPaletteInput,
            {"worksheet_name": "Sheet 2", "palette_name": "tableau10_0"},
            "Worksheet 'Sheet 2' has no field on Color; "
            "add one with add_mark_property first.",
            id="color-palette",
        ),
        pytest.param(
            modify_workbook_format,
            ModifyWorkbookFormatInput,
            {"worksheet_names": ["Sheet 2"], "mark_palette": "tableau10_0"},
            "No targeted worksheet has a field on Color for mark_palette; "
            "add one with add_mark_property.",
            id="mark-palette",
        ),
        pytest.param(
            remove_mark_property,
            RemoveMarkPropertyInput,
            {"worksheet_name": "Sheet 2", "mark_property": "shape"},
            "No field on mark property 'shape' of worksheet 'Sheet 2'. "
            "describe_workbook with sheet_name shows the mark properties.",
            id="remove-mark-property",
        ),
    ],
)
def test_no_field_on_mark_property(
    write_twb: WriteTwb,
    run_tool: RunTool,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(PLAIN_TWB)

    with _refused(message):
        run_tool(tool, model, file_path=str(path), **fields)


def test_unmatched_annotation_text_lists_the_annotations(
    sheet_workbook: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    for text in ("The peak", "A low point"):
        run_tool(
            add_annotation,
            AddAnnotationInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            text=text,
            rows_position=[1, 2],
            columns_position=["East"],
        )

    with _refused(
        "No matching annotations found. "
        "Annotations on 'Sheet 1': 'The peak', 'A low point'."
    ):
        run_tool(
            remove_annotation,
            RemoveAnnotationInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            text="Nope",
        )


def test_unknown_parameter_in_tooltip(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(PLAIN_TWB)
    run_tool(
        add_parameter,
        AddParameterInput,
        file_path=str(path),
        parameter_name="Limit",
        current_value="1",
        allowable_values="all",
    )

    with _refused(
        "Unknown field [Zzz] in datasource 'Parameters'. "
        "list_parameters shows the names."
    ):
        run_tool(
            modify_tooltip,
            ModifyTooltipInput,
            file_path=str(path),
            worksheet_name="Sheet 2",
            tooltip_lines=[{"segments": [{"text": "<[Parameters].[Zzz]>"}]}],
        )
