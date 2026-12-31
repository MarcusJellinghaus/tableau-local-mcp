"""The tool calls on docs/workbook-structure.md match the tools.

A call is written `name(input, input?)` without the `tableau_` prefix; `?` marks an optional
input, a closing `…` stands for more inputs. The tools are read from tool_snapshot.json, which
test_tool_snapshot.py keeps equal to the registered tools.
"""

import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
PAGE = REPO / "docs" / "workbook-structure.md"
SNAPSHOT = Path(__file__).with_name("tool_snapshot.json")
_CALL = re.compile(r"`([a-z_]+)\(([^`()]*)\)`")
_BARE = re.compile(r"`([a-z_]+)`")


def _inputs(tool: dict[str, Any]) -> dict[str, bool]:
    """{input name: required} of the tool's input model."""
    schema = tool["inputSchema"]
    model = schema["$defs"][schema["properties"]["params"]["$ref"].rsplit("/", 1)[-1]]
    required = model.get("required", [])
    return {name: name in required for name in model["properties"]}


def _tool_named(tools: dict[str, Any], name: str) -> Any:
    """The tool the page calls `name`: registered with or without the prefix."""
    return tools.get(name) or tools.get(f"tableau_{name}")


def test_tool_calls_match_tools() -> None:
    tools: dict[str, Any] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    calls = _CALL.findall(PAGE.read_text(encoding="utf-8"))
    assert calls
    errors: list[str] = []
    for name, args in calls:
        tool = _tool_named(tools, name)
        if tool is None:
            errors.append(f"{name}: no such tool")
            continue
        inputs = _inputs(tool)
        for arg in (part.strip() for part in args.split(",")):
            if arg in ("", "…"):
                continue
            key = arg.removesuffix("?")
            if key not in inputs:
                errors.append(f"{name}: no input {key}")
            elif inputs[key] == arg.endswith("?"):
                errors.append(
                    f"{name}: {key} is {'required' if inputs[key] else 'optional'}"
                )
    assert errors == []


def test_tool_names_are_written_as_calls() -> None:
    """A bare `name` that is a tool would escape the call check above."""
    tools: dict[str, Any] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    bare = _BARE.findall(PAGE.read_text(encoding="utf-8"))
    # A name written with its prefix is the full tool name, not a call.
    assert (
        sorted(
            {
                name
                for name in bare
                if not name.startswith("tableau_") and _tool_named(tools, name)
            }
        )
        == []
    )
