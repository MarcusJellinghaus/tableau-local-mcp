"""Round trips: each edit tool's change survives save and a fresh parse of the file on disk."""

import asyncio
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import server
from tableau_local_mcp.tools import (
    dashboards,
    encodings,
    formatting,
    parameters,
    sets,
    worksheets_create,
)
from tableau_local_mcp.tools import hyper as hyper_tools

COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'
FORMAT_XPATH = (
    ".//column[@name='[Amount]']/format[@attr='format-string'][@value='$#,##0']"
)


def _save(path: Path, original: bytes) -> None:
    """Save once; assert exactly one .bak next to path, holding `original`."""
    asyncio.run(
        server.tableau_save_workbook(server.SaveWorkbookInput(filepath=str(path)))
    )
    assert [backup.read_bytes() for backup in path.parent.glob("*.bak")] == [original]


CASES = [
    pytest.param(
        parameters.tableau_add_parameter,
        parameters.AddParameterInput,
        {"param_name": "Threshold", "datatype": "integer", "current_value": "5"},
        ".//datasource[@name='Parameters']/column[@caption='Threshold']",
        id="parameter",
    ),
    pytest.param(
        sets.tableau_add_set,
        sets.AddSetInput,
        {"set_name": "West Only", "field_name": "Region", "members": ["West"]},
        ".//datasource[@name='federated.sales']/group[@caption='West Only']",
        id="set",
    ),
    pytest.param(
        worksheets_create.tableau_create_worksheet,
        worksheets_create.CreateWorksheetInput,
        {"worksheet_name": "By Region", "rows": ["Region"], "cols": ["Amount"]},
        ".//worksheet[@name='By Region']",
        id="worksheet",
    ),
    pytest.param(
        dashboards.tableau_create_dashboard,
        dashboards.CreateDashboardInput,
        {"dashboard_name": "Overview", "worksheets": [{"worksheet_name": "Sheet 1"}]},
        ".//dashboard[@name='Overview']//zone[@name='Sheet 1']",
        id="dashboard",
    ),
    pytest.param(
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        FORMAT_XPATH,
        id="format",
    ),
    pytest.param(
        encodings.tableau_set_color_palette,
        encodings.SetColorPaletteInput,
        {"worksheet_name": "Sheet 1", "mark_color": "#4e79a7"},
        ".//worksheet[@name='Sheet 1']/style/style-rule[@element='mark']"
        "/format[@attr='mark-color'][@value='#4e79a7']",
        id="color",
    ),
]


@pytest.mark.parametrize("tool, model, args, xpath", CASES)
def test_round_trip(
    rich_twb_path: Path, tool: Any, model: Any, args: dict[str, Any], xpath: str
) -> None:
    original = rich_twb_path.read_bytes()
    asyncio.run(tool(model(filepath=str(rich_twb_path), **args)))
    _save(rich_twb_path, original)
    assert etree.parse(str(rich_twb_path)).find(xpath) is not None


def test_twbx_round_trip_keeps_hyper_extract(
    rich_twbx_path: Path, session_credit_hyper: Path
) -> None:
    original = rich_twbx_path.read_bytes()
    hyper = session_credit_hyper.read_bytes()
    asyncio.run(
        formatting.tableau_format_field(
            formatting.FormatFieldInput(
                filepath=str(rich_twbx_path),
                field_name="Amount",
                format_string="$#,##0",
            )
        )
    )
    _save(rich_twbx_path, original)

    with zipfile.ZipFile(rich_twbx_path) as archive:
        assert archive.read("Data/Extracts/rich.hyper") == hyper
        root = etree.fromstring(archive.read("rich.twb"))
    assert root.find(FORMAT_XPATH) is not None

    result = asyncio.run(
        hyper_tools.tableau_query_hyper(
            hyper_tools.HyperQueryInput(filepath=str(rich_twbx_path), sql=COUNT_SQL)
        )
    )
    assert "| 50 |" in result


def test_create_worksheet_unknown_measure_filter(rich_twb_path: Path) -> None:
    result = asyncio.run(
        worksheets_create.tableau_create_worksheet(
            worksheets_create.CreateWorksheetInput.model_validate(
                {
                    "filepath": str(rich_twb_path),
                    "worksheet_name": "Grid",
                    "measure_filter": ["Nope"],
                }
            )
        )
    )
    assert result.startswith("Error: Could not resolve fields:")


def test_create_worksheet_measure_filter_round_trip(rich_twb_path: Path) -> None:
    original = rich_twb_path.read_bytes()
    reply = asyncio.run(
        worksheets_create.tableau_create_worksheet(
            worksheets_create.CreateWorksheetInput.model_validate(
                {
                    "filepath": str(rich_twb_path),
                    "worksheet_name": "Grid",
                    "measure_filter": ["Amount"],
                    "label": "Region",
                    "mark_type": "Bar",
                }
            )
        )
    )
    _save(rich_twb_path, original)

    raw = rich_twb_path.read_bytes()
    ws = etree.fromstring(raw).find(".//worksheets/worksheet[@name='Grid']")
    assert ws is not None
    assert b"&amp;quot;" not in raw

    view = ws.find("table/view")
    assert view is not None
    filter_elem = view.find("filter[@column='[federated.sales].[:Measure Names]']")
    assert filter_elem is not None
    assert ws.find("table/filter") is None
    children = list(view)
    aggregation = view.find("aggregation")
    assert aggregation is not None
    assert children.index(filter_elem) < children.index(aggregation)

    member = filter_elem.find(
        "groupfilter[@function='union']/groupfilter[@function='member']"
    )
    assert member is not None
    assert member.get("member") == '"[federated.sales].[sum:Amount:qk]"'
    assert member.get("level") == "[:Measure Names]"

    instance_columns = [
        ci.get("column", "")
        for ci in ws.findall("table/view/datasource-dependencies/column-instance")
    ]
    assert instance_columns
    assert not [column for column in instance_columns if "[[" in column]

    mark = ws.find("table/panes/pane/mark")
    assert mark is not None
    assert mark.get("class") == "Square"
    text = ws.find("table/panes/pane/encodings/text")
    assert text is not None
    assert text.get("column", "").endswith("[Multiple Values]")
    assert "**Mark type:** Square" in reply
    assert "replaced label 'Region'" in reply
    assert "replaced mark type 'Bar'" in reply
    cols = ws.find("table/cols")
    assert cols is not None
    assert "[:Measure Names]" in (cols.text or "")
