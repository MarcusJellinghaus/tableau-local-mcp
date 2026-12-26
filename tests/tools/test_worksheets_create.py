"""tableau_create_worksheet: the title goes through the shared layout-title helper."""

import asyncio
from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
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
