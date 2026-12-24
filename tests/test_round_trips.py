"""Round trips: each edit tool's change survives save and a fresh parse of the file on disk."""

import asyncio
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

import server

COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'
FORMAT_XPATH = ".//column[@name='[Amount]']/format[@attr='format-string'][@value='$#,##0']"


def _save(path: Path, original: bytes) -> None:
    """Save once; assert exactly one .bak next to path, holding `original`."""
    asyncio.run(server.tableau_save_workbook(server.SaveWorkbookInput(filepath=str(path))))
    assert [backup.read_bytes() for backup in path.parent.glob("*.bak")] == [original]


CASES = [
    pytest.param(
        server.tableau_add_parameter,
        server.AddParameterInput,
        {"param_name": "Threshold", "datatype": "integer", "current_value": "5"},
        ".//datasource[@name='Parameters']/column[@caption='Threshold']",
        id="parameter",
    ),
    pytest.param(
        server.tableau_add_set,
        server.AddSetInput,
        {"set_name": "West Only", "field_name": "Region", "members": ["West"]},
        ".//datasource[@name='federated.sales']/group[@caption='West Only']",
        id="set",
    ),
    pytest.param(
        server.tableau_create_worksheet,
        server.CreateWorksheetInput,
        {"worksheet_name": "By Region", "rows": ["Region"], "cols": ["Amount"]},
        ".//worksheet[@name='By Region']",
        id="worksheet",
    ),
    pytest.param(
        server.tableau_create_dashboard,
        server.CreateDashboardInput,
        {"dashboard_name": "Overview", "worksheets": [{"worksheet_name": "Sheet 1"}]},
        ".//dashboard[@name='Overview']//zone[@name='Sheet 1']",
        id="dashboard",
    ),
    pytest.param(
        server.tableau_format_field,
        server.FormatFieldInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        FORMAT_XPATH,
        id="format",
    ),
    pytest.param(
        server.tableau_set_color_palette,
        server.SetColorPaletteInput,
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
        server.tableau_format_field(
            server.FormatFieldInput(
                filepath=str(rich_twbx_path), field_name="Amount", format_string="$#,##0"
            )
        )
    )
    _save(rich_twbx_path, original)

    with zipfile.ZipFile(rich_twbx_path) as archive:
        assert archive.read("Data/Extracts/rich.hyper") == hyper
        root = etree.fromstring(archive.read("rich.twb"))
    assert root.find(FORMAT_XPATH) is not None

    result = asyncio.run(
        server.tableau_query_hyper(
            server.HyperQueryInput(filepath=str(rich_twbx_path), sql=COUNT_SQL)
        )
    )
    assert "| 50 |" in result


def test_create_worksheet_unknown_measure_filter(rich_twb_path: Path) -> None:
    result = asyncio.run(
        server.tableau_create_worksheet(
            server.CreateWorksheetInput(
                filepath=str(rich_twb_path), worksheet_name="Grid", measure_filter=["Nope"]
            )
        )
    )
    assert result.startswith("Error: Could not resolve fields:")
