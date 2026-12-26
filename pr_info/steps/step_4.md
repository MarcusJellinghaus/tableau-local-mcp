# Step 4 — `tableau_remove_encoding` switches the labels off

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` only. Steps 1–3
> are done. Write the tests first, then the change, and make the project's checks pass.
> One commit.

## Precondition

`_set_mark_labels` exists in `src/tableau_local_mcp/worksheet_xml.py` and `tableau_add_encoding`
writes `mark-labels-show` (step 3). If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py` — `tableau_remove_encoding`
- `tests/tools/test_encodings.py`

## WHAT

No new function. For tag `text`, `tableau_remove_encoding` calls `_set_mark_labels(pane, False)`
on each pane whose `<encodings>` lost a text encoding, including the older
`<encoding attr='label'>` / `<encoding attr='text'>` form the loop already removes.

## HOW

- `_set_mark_labels` is already imported by step 3.
- Inside the existing `for encodings in ws.findall(".//pane/encodings")` loop: a local flag per
  `<encodings>`; after its inner loop, call the helper on `encodings.getparent()`.

## ALGORITHM

```
for encodings in ws.findall(".//pane/encodings"):
    hit = False
    for enc in list(encodings): if it matches tag (as today): remove it; hit = removed = True
    pane = encodings.getparent()
    if hit and tag == "text" and pane is not None: _set_mark_labels(pane, False)
```

## DATA

Reply text unchanged; the "No '…' encoding found" error stays as it is.

## TESTS

`tests/tools/test_encodings.py`, on "Sheet 2" of `BASE_TWB`, reusing step 3's format helper:

- Parametrized over `encoding_type` `"label"` and `"text"`: add the encoding, then remove it
  with the same `encoding_type` → no `encodings/text`, and the pane has no `style` child.
- Pane prepared with a mark rule holding `mark-color` `#FF0000`; add a label, remove it →
  the pairs are exactly `[("mark-color", "#FF0000")]`; `schema_errors(path) == []`.

Slow or integration tests: none.
