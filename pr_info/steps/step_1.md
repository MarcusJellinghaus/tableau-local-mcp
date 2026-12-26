# Step 1: `_zone_kind` in `xml_helpers.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` (issue #99). Write the
tests first, then the code, and make all checks pass. One commit.

## Prerequisite

Before step 1, rebase the branch onto `origin/main`, so that it contains #139 (`e2b5520`) and
`src/tableau_local_mcp/action_describe.py`.

## Precondition

Checked only after that rebase: the branch must contain #139
(`src/tableau_local_mcp/action_describe.py` exists). If it doesn't, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new `_ZONE_KINDS`, `_zone_kind`
- `src/tableau_local_mcp/action_xml.py`: `_dashboard_sheets`
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_list_dashboards`
- `docs/architecture/architecture.md`: the `xml_helpers.py` bullet gains "the zone kind
  `_zone_kind`"

## WHAT

```python
# Raw zone kinds -> the word the dashboard tools take
_ZONE_KINDS: dict[str, str] = {
    "visual": "worksheet",
    "layout-basic": "container",
    "empty": "blank",
    "bitmap": "image",
    "paramctrl": "parameter",
    "color": "color-legend",
    "size": "size-legend",
    "shape": "shape-legend",
}

def _zone_kind(zone: etree._Element) -> str:
    """Tell the kind of a dashboard zone in the words the dashboard tools take."""
```

## ALGORITHM

```
raw = zone.get("type-v2") or zone.get("type")
if raw is None: raw = first value of an attribute whose name ends with ".type-v2" or ".type"
if raw is None: return "worksheet" if zone.get("name") else "?"
if raw == "layout-flow" and zone.get("param") in ("vert", "horz"): return zone.get("param")
return _ZONE_KINDS.get(raw, raw)
```

## HOW

- `_dashboard_sheets`: replace `zone.get("type-v2") is None` with
  `_zone_kind(zone) == "worksheet"`; keep the name and "is a worksheet" checks. Update its
  docstring (a zone counts when its kind is `worksheet`).
- `tableau_list_dashboards`: `ws_zones = [z for z in zones if _zone_kind(z) == "worksheet"]`.
- Import `_zone_kind` from `tableau_local_mcp.xml_helpers` in both. `action_xml.py` must not grow
  noticeably; the change is a one-line swap plus the import.

## DATA

`_zone_kind` returns a non-empty `str`: a tool word, the raw value for any other kind
(`highlighter`, `layout-flow` without `vert`/`horz`, …), or `"?"`.

## TESTS

- `tests/test_xml_helpers.py`: parametrized `_zone_kind` on `etree.Element("zone", attrib)`:
  - each `_ZONE_KINDS` entry; `filter`, `title`, `text`, `web` unchanged
  - `layout-flow` with `param='vert'` / `'horz'`, and without `param` → `layout-flow`
  - no kind with a name → `worksheet`; no kind, no name → `?`
  - old `type='filter'` → `filter`; prefixed `_.fcp.X.true...type-v2='filter'` → `filter`
  - `type-v2` wins over `type`; unknown `highlighter` → `highlighter`
- New `tests/tools/test_dashboard_zones.py` (hand-written `.twb` through `write_twb`):
  `tableau_list_dashboards` counts a `type-v2='visual'` zone as a worksheet zone and a
  `type='filter'` zone of the same sheet not
- New `tests/test_action_xml.py` (inline XML parsed with `etree.fromstring`): `_dashboard_sheets`
  returns the sheet of a `visual` zone and skips a `type='filter'` zone
- Slow or integration tests: none.
