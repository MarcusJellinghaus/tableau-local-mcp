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
    actions,
    annotations,
    calc_fields,
    color_palette,
    dashboards,
    describe_workbook,
    extracts,
    field_organization,
    field_properties,
    filters_data_source,
    filters_worksheet,
    formatting,
    mark_properties,
    parameters,
    sets,
    sorts,
    workbook,
    workbook_format,
    worksheets_combo,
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
    extracts.enable_query_tool()
    lax = [
        f"{tool.name}: {name}"
        for tool in asyncio.run(app.mcp.list_tools())
        for name, definition in tool.inputSchema.get("$defs", {}).items()
        if "properties" in definition
        and definition.get("additionalProperties") is not False
    ]
    assert lax == []


def test_params_class_is_named_after_its_tool() -> None:
    extracts.enable_query_tool()
    misnamed = []
    for tool in asyncio.run(app.mcp.list_tools()):
        ref = tool.inputSchema["properties"]["params"]["$ref"]
        expected = "".join(word.title() for word in tool.name.split("_")) + "Input"
        if ref != f"#/$defs/{expected}":
            misnamed.append(tool.name)
    assert misnamed == []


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
        color_palette.ModifyColorPaletteInput,
        dashboards.CreateDashboardInput,
        dashboards.DashboardWorksheetInput,
        dashboards.RemoveDashboardInput,
        mark_properties.AddMarkPropertyInput,
        mark_properties.RemoveMarkPropertyInput,
        mark_properties.ModifyLegendInput,
        filters_data_source.RemoveDataSourceFilterInput,
        filters_worksheet.AddRelativeDateFilterInput,
        filters_worksheet.RemoveWorksheetFilterInput,
        formatting.ModifyAxisInput,
        formatting.ModifyWorksheetFormatInput,
        sorts.AddSortInput,
        sorts.RemoveSortInput,
        workbook.ModifyDataSourceInput,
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


@pytest.mark.parametrize(
    ("model", "names"),
    [
        (parameters.ListParametersInput, "name"),
        (
            parameters.AddParameterInput,
            "param_name datatype domain_type allowed_values",
        ),
        (parameters.RemoveParameterInput, "param_name"),
        (
            parameters.ModifyParameterInput,
            "param_name new_value new_min new_max new_step new_allowed_values",
        ),
        (sets.ListSetsInput, "name"),
        (
            sets.ModifySetInput,
            "new_members new_top_n new_top_direction new_top_by_field",
        ),
        (calc_fields.ModifyCalculatedFieldInput, "new_formula new_datatype"),
        (describe_workbook.DescribeWorkbookInput, "name"),
        (extracts.DescribeExtractTableInput, "field"),
        (workbook.ModifyDataSourceInput, "new_caption"),
        (workbook.ModifyConnectionInput, "dbname filename"),
        (worksheets_create.DuplicateWorksheetInput, "source_worksheet"),
        (worksheets_create.CreateWorksheetInput, "cols measure_filter"),
        (worksheets_combo.CreateComboChartInput, "measure_1_mark measure_2_mark"),
        (annotations.RemoveReferenceLineInput, "refline_id"),
        (annotations.AddAnnotationInput, "cols_position"),
        (annotations.RemoveAnnotationInput, "text_match"),
        (annotations.AddTotalsInput, "row_totals col_totals"),
        (mark_properties.AddMarkPropertyInput, "encoding_type"),
        (mark_properties.RemoveMarkPropertyInput, "encoding_type"),
        (mark_properties.ModifyLegendInput, "legend_type"),
        (field_properties.ModifyFieldInput, "geo_role"),
        (field_organization.ModifyFolderInput, "role"),
        (formatting.ModifyWorksheetFormatInput, "mark_transparency"),
        (
            workbook_format.ModifyWorkbookFormatInput,
            "theme_name font_family header_font_family text_color",
        ),
    ],
)
def test_old_input_names_are_refused(model: type[BaseModel], names: str) -> None:
    old = names.split()
    with pytest.raises(ValidationError) as caught:
        model.model_validate(dict.fromkeys(old, "x"))
    refused = [
        error["loc"][0]
        for error in caught.value.errors()
        if error["type"] == "extra_forbidden"
    ]
    assert refused == old


@pytest.mark.parametrize("value", ["on-select", "on-hover", "on-menu", "explicit"])
def test_xml_words_of_activation_are_refused(value: str) -> None:
    with pytest.raises(
        ValidationError, match="activation must be one of: hover, menu, select"
    ):
        actions.AddActionInput.model_validate({"activation": value})


def test_xml_word_of_allowable_values_is_refused() -> None:
    with pytest.raises(
        ValidationError, match="allowable_values must be one of: all, list, range"
    ):
        parameters.AddParameterInput.model_validate({"allowable_values": "any"})
