# Step 5 — `tableau_build_layout_tree`: unknown node keys and bad or empty text are errors

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) only.
Write the tests first, see them fail, then implement. One commit: tests + implementation, all
project checks passing. Step 4 must be done: this step uses `_has_text`.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_tree.py` — `_NODE_KEYS`, `_build_zone`
- `tests/tools/test_dashboard_tree.py` — add tests

## WHAT

```python
# Node type -> its own keys; every node also takes type, x, y, w, h
_NODE_KEYS: dict[str, tuple[str, ...]] = {
    "vert": ("children",),
    "horz": ("children",),
    "worksheet": ("name",),
    "filter": ("worksheet", "field"),
    "text": ("text",),
    "blank": (),
}
_NODE_TYPES = ", ".join(_NODE_KEYS)
```

`_build_zone` reads and checks the type and keys right after the dict check, before x/y/w/h.
The final `else: raise ... Unknown node type` branch becomes the `blank` branch, since unknown
types are refused earlier. Update the `Raises:` docstring.

## HOW

`dashboard_tree.py` imports `_has_text` from `dashboard_xml`. Errors are `ValueError`, which the
tool already turns into `Error: ...` without storing the workbook.

## ALGORITHM

```
kind = node.get("type", "vert")
if not isinstance(kind, str) or kind not in _NODE_KEYS: raise ValueError(f"Unknown node type '{kind}'. Use: {_NODE_TYPES}")
valid = ("type", *_NODE_KEYS[kind], "x", "y", "w", "h")
for key in node: if key not in valid: raise ValueError(f"Unknown key '{key}' in a {kind} node. Use: {', '.join(valid)}.")
# text branch, before _add_zone:
text = node.get("text"); if isinstance(text, bool) or not isinstance(text, (str, int, float)) or not _has_text(str(text)):
    raise ValueError("A text node needs 'text', a string or number; for an empty area use type 'blank'.")
```

## DATA

Example messages:

- `Unknown key 'content' in a text node. Use: type, text, x, y, w, h.`
- `Unknown key 'worksheets' in a vert node. Use: type, children, x, y, w, h.`
- `A text node needs 'text', a string or number; for an empty area use type 'blank'.`

A number as text is written as `str(value)`.

## TESTS

Add to `tests/tools/test_dashboard_tree.py`; each error case asserts the exact reply
(`Error: ` + message) and an unchanged workbook (`_workbook_bytes`).

- Unknown key for each node type, parametrized: vert `worksheets`, horz `content`, worksheet
  `title`, filter `name`, text `content`, blank `text`, and a root without `type` with
  `worksheets` (reported as a vert node).
- Key check before range check: `{"type": "text", "content": "x", "w": -1}` → the unknown-key error.
- Text values, parametrized: missing, `None`, `[]`, `{}`, `True`, `""`, `"  "`, `"<b></b>"` → error.
- `{"type": "text", "text": 2026}`: success, the zone's run text is `"2026"`.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py`
(`build_layout_tree-all_node_types` must still pass), `tests/test_failed_calls.py`,
`tests/test_name_lookups.py`.
