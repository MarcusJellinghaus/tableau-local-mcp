# Step 1 — `_zone_kind` helper in `xml_helpers.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
only. Write the test first, then the helper. Produce exactly one commit with tests,
implementation and all checks passing.

## Precondition

If `xml_helpers.py` already defines `_zone_kind` (for example because #99 was merged and
this branch rebased), check that `_zone_kind(etree.Element("zone", {"name": "S"}))` and
`_zone_kind(etree.Element("zone", {"name": "S", "type-v2": "visual"}))` both return
`"worksheet"` and that `test_zone_kind` exists. If so, this step adds nothing: go on with
step 2 and make no commit for this step. If `_zone_kind` exists but behaves differently,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new constant and function, placed right after
  `_DASHBOARD_ORDER` and before `_insert_in_order`.
- `tests/test_xml_helpers.py`: new test at the top, after the imports.

## WHAT

Copy byte for byte from branch
`origin/99-tableau-analyze-visuals-describes-dashboards-wrongly-and-leaves-out-zone-ids-and-positions`
(`git show <branch>:src/tableau_local_mcp/xml_helpers.py`), so the later rebase is a no-op:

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
    """Tell the kind of a dashboard zone in the words the dashboard tools take.

    The kind is read from ``type-v2``, then ``type`` (older files), then an
    attribute whose name ends in ``.type-v2`` or ``.type`` (prefixed forms such as
    ``_.fcp.X.true...type-v2``). A zone without a kind but with a name is a
    worksheet; a ``layout-flow`` with ``param`` ``vert`` or ``horz`` is that
    container. Kinds not in ``_ZONE_KINDS`` are returned unchanged.

    Returns:
        The tool word, the raw kind, or ``"?"`` for a zone with neither kind nor name.
    """
```

## ALGORITHM

```
raw = zone.type-v2 or zone.type
if not raw: raw = first non-empty value of an attribute whose name ends in ".type-v2"/".type"
if not raw: return "worksheet" if zone has a name else "?"
if raw == "layout-flow" and param in ("vert", "horz"): return param
return _ZONE_KINDS.get(raw, raw)
```

## HOW

No caller yet; steps 2 and 3 import it. No change to `.importlinter`: `worksheet_xml` and
`tools` may already import `xml_helpers`.

## DATA

Returns a `str`: `"worksheet"`, `"container"`, `"blank"`, `"image"`, `"parameter"`,
`"color-legend"`, `"size-legend"`, `"shape-legend"`, `"vert"`, `"horz"`, any other raw
kind unchanged (`"filter"`, `"title"`, …), or `"?"`.

## TESTS

- `tests/test_xml_helpers.py`: add `_ZONE_KINDS` and `_zone_kind` to the import from
  `tableau_local_mcp.xml_helpers`, `import pytest`, and the parametrized
  `test_zone_kind(attrib, kind)` from the #99 branch:
  every `_ZONE_KINDS` entry; `filter`, `title`, `text`, `web` unchanged; `layout-flow`
  with `vert`, `horz` and without `param`; `{"name": "Sheet 1"}` → `worksheet`;
  `{}` → `?`; `{"type": "filter", "name": "Sheet 1"}` → `filter`;
  `{"_.fcp.SetMembershipControl.true...type-v2": "filter"}` → `filter`;
  `{"type-v2": "title", "type": "filter"}` → `title`;
  `{"type-v2": "highlighter"}` → `highlighter`.
- Slow or integration tests: none.
