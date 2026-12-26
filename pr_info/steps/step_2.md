# Step 2: URL actions as `<link>`; `_action_info` reads both forms

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 2 only. Step 1 is done. Tests
first (they must fail before the change), then the code, then all project checks pass. One commit.

## Goal

A URL action is written as `<link caption expression="…"/>` with no `<command>`, as the schema
points to. `tableau_list_actions` and `tableau_analyze_visuals` still show it as a URL, and still
read the old `tsc:tsl-navigate` form of existing workbooks.

## WHERE

- `src/tableau_local_mcp/action_xml.py`: `_add_link`, `_action_info`.
- `src/tableau_local_mcp/tools/actions.py`: URL branch of `tableau_add_action`, docstring.
- `tests/tools/test_actions.py`.

## WHAT

```python
def _add_link(action: etree._Element, caption: str, expression: str) -> etree._Element:
    """Append <link caption delimiter="," escape="\\" expression include-null="true"
    multi-select="true" url-escape="true"/>. Used for URLs and (Step 3) field mappings."""

def _action_info(action: etree._Element) -> tuple[str, str]:
    """(type, url). Type from the command (_COMMAND_TYPES); else from <link>: an expression
    starting with "tsl:" is a filter, any other a URL; else type-v2/type.
    URL from a non-tsl: link expression, else from the old url param."""
```

## HOW

- URL branch: `action = _new_action(...)`, `_add_source(...)`, `_add_link(action, action_name, url)`.
  The URL is written unchanged, placeholders such as `<Category>` included; no `url-action-type`.
- Docstring of `tableau_add_action` shows the URL form.

## ALGORITHM (`_action_info`)

```
command = action.find("command"); link = action.find("link")
expr = link.get("expression", "") if link is not None else ""
type = _COMMAND_TYPES.get(command name) or ("filter" if expr.startswith("tsl:") else "url" if link is not None else "") or type-v2/type
url = expr if link is not None and not expr.startswith("tsl:") else url param of command ("" if none)
```

## DATA

`_action_info` returns `("url", "https://…")` for both URL forms, `("filter", "")` for a filter
with a mapping link.

## TESTS

`tests/tools/test_actions.py`:

- URL action: `schema_errors == []`; `<link>` has `caption` = action name and `expression` =
  the URL unchanged (test with `https://example.com/<Category>`); no `<command>`.
- URL action with several sources: one `<source>` with `<exclude-sheet>`.
- `tableau_list_actions` on a hand-written old-form action
  (`<command command="tsc:tsl-navigate"><param name="url" …/>`) still shows the URL.
- Existing `test_url_action` and `test_analyze_visuals_shows_type_and_url` keep passing.

Slow or integration tests: none.
