# Step 3 — `tableau_add_encoding` shows the labels it writes

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` only. Step 1
> (`_set_mark_labels` in `worksheet_xml.py`) is done. Write the tests first, then the change,
> and make the project's checks pass. One commit.

## Precondition

`_set_mark_labels` exists in `src/tableau_local_mcp/worksheet_xml.py`. If not, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py` — `tableau_add_encoding`
- `tests/tools/test_encodings.py`

## WHAT

No new function. `tableau_add_encoding` calls `_set_mark_labels(pane, True)` when the shelf's
tag is `text` (encoding types `label` and `text`).

## HOW

- Add `_set_mark_labels` to the existing `from tableau_local_mcp.worksheet_xml import (...)`.
- Call it right after `etree.SubElement(encodings, tag, column=ref)`, on the same `pane`
  (`_first_pane(table)`).

## ALGORITHM

```
etree.SubElement(encodings, tag, column=ref)      # as today
if tag == "text": _set_mark_labels(pane, True)
_add_dependencies(...)                              # as today
```

## DATA

Reply text unchanged.

## TESTS

`tests/tools/test_encodings.py`, on "Sheet 2" of `BASE_TWB` (its pane holds `<encodings />`,
once in the workbook). One small helper returns the `(attr, value)` pairs of the pane's
`style/style-rule[@element='mark']/format`.

- Parametrized over `encoding_type` `"label"` and `"text"` with `field_name="Amount"`: the pane's
  last child is `style`, and the pairs are exactly `[("mark-labels-show", "true")]`.
- Adding the label twice → still exactly `[("mark-labels-show", "true")]`.
- Parametrized over the pane's existing style, prepared with
  `BASE_TWB.replace("<encodings />", "<encodings /><style>…</style>")`:
  - a mark rule with `mark-color` `#FF0000` → `[("mark-color", "#FF0000"), ("mark-labels-show", "true")]`
  - a mark rule with `mark-labels-show='false'` → `[("mark-labels-show", "true")]`
  In both, the pane has one `<style>` and passes `schema_errors(path) == []`.

Slow or integration tests: none. The schema case `add_encoding-label` in
`tests/schema_cases/cases_marks.py` must keep passing.
