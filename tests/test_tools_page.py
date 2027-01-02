"""Guard test: `docs/tools.md` lists every tool once.

A tool counts as listed by a list item that starts with its name in backticks, so no other
list item on the page may start that way.
"""

import json
import re
from pathlib import Path

PAGE = Path(__file__).parents[1] / "docs" / "tools.md"
SNAPSHOT = Path(__file__).with_name("tool_snapshot.json")


def test_tools_page_lists_every_tool_once() -> None:
    page = PAGE.read_text(encoding="utf-8")
    names = re.findall(r"^- `(\w+)`", page, flags=re.MULTILINE)
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert sorted(names) == sorted(snapshot)
