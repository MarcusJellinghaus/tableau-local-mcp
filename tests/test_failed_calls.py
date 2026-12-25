"""Tool calls that fail leave the cached workbook unchanged, and changes that succeed are stored."""

import asyncio
from pathlib import Path

from tableau_local_mcp import state
from tableau_local_mcp.tools import themes


def test_apply_theme_header_font_only_is_a_change(rich_twb_path: Path) -> None:
    """A header font alone is a theme change: it is reported and stored in the cache."""
    result = asyncio.run(
        themes.tableau_apply_theme(
            themes.ApplyThemeInput(
                filepath=str(rich_twb_path),
                theme_name="T",
                header_font_family="Georgia",
            )
        )
    )

    assert result.startswith("Successfully applied theme")
    assert "Georgia" in result
    tree = state._workbook_cache[str(rich_twb_path)]
    assert (
        tree.find(
            ".//worksheet[@name='Sheet 1']//style-rule[@element='header']"
            "/format[@attr='font-family'][@value='Georgia']"
        )
        is not None
    )
