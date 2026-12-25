"""tableau_analyze_visuals: what it reports about dashboard zones."""

from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardObjectInput,
    tableau_add_dashboard_object,
)

IMAGE_URL = "https://example.com/logo.png"
WEB_URL = "https://example.com/page"


def test_image_and_web_zones_show_their_urls(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    for object_type, url in (("image", IMAGE_URL), ("web", WEB_URL)):
        reply = run_tool(
            tableau_add_dashboard_object,
            AddDashboardObjectInput,
            filepath=str(dashboard_workbook),
            dashboard_name="D",
            object_type=object_type,
            url=url,
        )
        assert reply.startswith("✅"), reply

    reply = run_tool(
        tableau_analyze_visuals,
        AnalyzeVisualsInput,
        filepath=str(dashboard_workbook),
        dashboard_name="D",
    )

    assert f"url: `{IMAGE_URL}`" in reply
    assert f"url: `{WEB_URL}`" in reply
    placements = reply.split("**Worksheet placements")[1].split("**Other elements")[0]
    assert IMAGE_URL not in placements
    assert WEB_URL not in placements
