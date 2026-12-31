"""Guard tests: every tool input model refuses inputs it doesn't know.

A model that ignores them drops a mistyped input silently, so the call does something
else than asked, up to removing everything instead of one item.
"""

import asyncio
import importlib
import pkgutil

import pytest
from pydantic import BaseModel, ValidationError

from tableau_local_mcp import app, server, tools  # noqa: F401
from tableau_local_mcp.models_common import ToolInput
from tableau_local_mcp.tools import (
    annotations,
    color_palette,
    dashboards,
    encodings,
    filters_datasource,
    filters_worksheet,
    formatting,
    hyper,
    sorts,
    workbook,
    worksheets_create,
    worksheets_manage,
)


def _tool_models() -> list[type[BaseModel]]:
    """The BaseModel subclasses defined in the modules of tableau_local_mcp.tools."""
    models: list[type[BaseModel]] = []
    for info in pkgutil.iter_modules(tools.__path__, f"{tools.__name__}."):
        module = importlib.import_module(info.name)
        models += [
            value
            for value in vars(module).values()
            if isinstance(value, type)
            and issubclass(value, BaseModel)
            and value.__module__ == module.__name__
        ]
    return models


def test_every_listed_schema_refuses_unknown_inputs() -> None:
    hyper.enable_query_tool()
    lax = [
        f"{tool.name}: {name}"
        for tool in asyncio.run(app.mcp.list_tools())
        for name, definition in tool.inputSchema.get("$defs", {}).items()
        if "properties" in definition
        and definition.get("additionalProperties") is not False
    ]
    assert lax == []


def test_every_tool_model_is_a_tool_input() -> None:
    models = _tool_models()
    assert models
    assert [model for model in models if not issubclass(model, ToolInput)] == []


@pytest.mark.parametrize(
    "model",
    [
        annotations.AddAnnotationInput,
        annotations.AddReferenceLineInput,
        annotations.RemoveAnnotationInput,
        annotations.RemoveReferenceLineInput,
        color_palette.SetColorPaletteInput,
        dashboards.CreateDashboardInput,
        dashboards.DashboardZoneInput,
        dashboards.RemoveDashboardInput,
        encodings.AddEncodingInput,
        encodings.RemoveEncodingInput,
        encodings.SetLegendInput,
        filters_datasource.RemoveDatasourceFilterInput,
        filters_worksheet.AddRelativeDateFilterInput,
        filters_worksheet.RemoveWorksheetFilterInput,
        formatting.SetAxisInput,
        formatting.SetWorksheetFormatInput,
        sorts.AddSortInput,
        sorts.RemoveSortInput,
        workbook.SetDatasourceCaptionInput,
        worksheets_create.DuplicateWorksheetInput,
        worksheets_manage.RemoveWorksheetInput,
    ],
)
def test_unknown_input_is_refused(model: type[BaseModel]) -> None:
    with pytest.raises(ValidationError) as caught:
        model.model_validate({"no_such_input": 1})
    assert (("no_such_input",), "extra_forbidden") in [
        (error["loc"], error["type"]) for error in caught.value.errors()
    ]
