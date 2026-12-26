# Step 5: listing tools show what an action really does

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 5 only. Steps 1–4 are done.
Tests first (they must fail before the change), then the code, then all project checks pass.
One commit.

## Goal

`tableau_list_actions` and `tableau_analyze_visuals` read the forms Steps 1–3 write: they show the
chosen sheets as sources, the target sheets, "menu" for `explicit`, the URL, and real field
mappings only. For a dashboard source without `exclude-sheet`, they list all its sheets. The two
not-found replies of `tableau_analyze_visuals` start with `Error`.

## WHERE

- `src/tableau_local_mcp/action_xml.py`: `_action_sheets`, `_link_mappings`, `_describe_action`.
- `src/tableau_local_mcp/tools/actions.py`: `tableau_list_actions` formats `_describe_action`.
- `src/tableau_local_mcp/tools/analysis_visuals.py`: `_analyze_actions` uses `_describe_action`;
  `_format_visual_analysis` adds activation and mappings lines; `Error` prefix on both not-found
  replies.
- Create `tests/tools/test_action_listing.py`.

## WHAT

```python
def _target_params(action: etree._Element) -> list[etree._Element]:
    """<param name="target"> of an action: command/param for <action> (none for
    tsc:tsl-navigate), params/param for nav-, edit-group- and edit-parameter-action."""

def _exclude_items(action: etree._Element) -> list[str]:
    """Names in the exclude param ([] when there is none): command/param for <action>,
    params/param for nav-, edit-group- and edit-parameter-action (same places as _target_params)."""

def _action_sheets(root: etree._Element, action: etree._Element
                   ) -> tuple[list[str] | None, list[str] | None]:
    """(sources, targets) as existing worksheet names, except that a nav-action's target param
    naming an existing dashboard yields that dashboard's name; None for a side the action doesn't
    express in sheets (no worksheet/dashboard source; no target param and no <target>)."""

def _link_mappings(action: etree._Element) -> list[tuple[str, str]]:
    """(source ref, target ref) pairs of a tsl: link expression; [] otherwise."""

def _describe_action(root: etree._Element, action: etree._Element) -> dict[str, Any]:
    """{"name", "type", "activation", "sources", "targets", "url", "mappings"} for formatting."""
```

`_action_sheets` and `_target_params` are reused in Steps 6 and 7.

## HOW

- `_describe_action` uses `_action_info` for type and URL; activation `explicit` and `on-menu`
  both read as `menu`; `sources`/`targets` from `_action_sheets` (None → `[]`).
- `tableau_list_actions` keeps its iteration (`.//action`) and its line format (`**Type:**`,
  `**Activation:** On Menu`, `**Source:**`, `**Target:**`, `**Field Mappings:**` with
  `` `src` → `tgt` ``, `**URL:**`). The old `srcfield`/`dstfield` reading of `<link>` goes.
- `tableau_analyze_visuals` keeps its iteration and adds `  - Activation: …` and
  `  - Field mappings: …` lines.
- Keep `analysis_visuals.py` and `actions.py` under 600 lines; if one would exceed it, move its
  action formatting into `action_xml.py`.

## ALGORITHM (`_action_sheets`)

```
worksheets = names of ./worksheets/worksheet; dashboards = {name: db} of ./dashboards/dashboard
src = action.find("source"): worksheet attr -> [it] if it exists else []; dashboard attr ->
      _dashboard_sheets(db) minus exclude-sheet names ([] if the dashboard is missing); else None
targets = None if no target param and no <target>; else for each target param value:
      dashboard -> for a nav-action [the dashboard name] (it navigates to the dashboard itself),
                   else _dashboard_sheets(db) minus _exclude_items;
      worksheet -> [it]; missing -> []
      plus <target worksheet=…> that exist (and <target dashboard=…> as a dashboard)
return src, deduplicated targets
```

## ALGORITHM (`_link_mappings`)

```
expr = link expression; if not expr.startswith("tsl:") or "?" not in expr: return []
for part in expr.split("?", 1)[1].split("&"):
    target, _, rest = part.partition("~s0=")
    pairs.append((rest.removeprefix("<").removesuffix("~na>"), unquote(target)))
```

## DATA

`_describe_action` example: `{"name": "F", "type": "filter", "activation": "menu",
"sources": ["Sheet 1", "Sheet 2"], "targets": ["Sheet 3"], "url": "", "mappings": [(src, tgt)]}`.

## TESTS

Create `tests/tools/test_action_listing.py` (`action_workbook` fixture); each case for both tools:

- several sources (`exclude-sheet` form) → both chosen sheets listed, not `[Dashboard] Dash`.
- hand-written dashboard source without `exclude-sheet` → all sheets of the dashboard listed.
- targets listed: dashboard sheets minus `exclude`.
- `activation="on-menu"` → shown as menu.
- URL `<link>` → type URL, the URL shown, no field mapping line (`?` → `?` gone).
- filter with a mapping → `[…Region…]` → `[…Order Date…]` shown, type Filter, no URL.
- `tableau_analyze_visuals` with an unknown worksheet name and an unknown dashboard name: replies
  start with `Error`.

Existing tests in `tests/tools/test_actions.py` and `tests/tools/test_analysis_visuals.py` keep
passing.

Slow or integration tests: none.
