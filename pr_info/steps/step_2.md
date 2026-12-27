# Step 2 — No "Removing the sheet also works" when the field's sheets are all sheets (SET-08)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 2 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/field_removal.py` — `_refusal`
- `tests/test_field_removal_refusal.py`, `tests/removal_samples.py` (a sample edit if needed)

## WHAT

Replace the condition of the note in `_refusal(root, ds, elem, uses) -> str`:

```python
sheets = {u.name for u in uses if u.kind == "sheet"}
every_sheet = {w.get("name", "") for w in root.findall("./worksheets/worksheet")}
if sheets and not sheets >= every_sheet:
    notes.append("Removing the sheet also works.")
```

## HOW

`_refusal` is shared by `tableau_remove_calculated_field`, `tableau_remove_set` and
`tableau_remove_parameter`, so all three get the fix. `uses` are the blocking uses, i.e.
"the sheets that use the field". Only direct children of `<worksheets>` count (a story
holds nested copies).

## ALGORITHM

```
sheets   = names of blocking uses with kind "sheet"
all      = names of ./worksheets/worksheet
if sheets is empty            -> no note
if sheets covers all          -> no note
else                          -> "Removing the sheet also works."
```

## DATA

The error text loses only that sentence; every other line is unchanged.

## TESTS

- `tests/test_field_removal_refusal.py`:
  - a calculated field used on every worksheet → no "Removing the sheet also works."
    (build a book where all sheets use it, e.g. Net also on "Sheet 2", or a book with only
    "Sheet 1"; add the edit to `tests/removal_samples.py` if none exists)
  - a set used on the only remaining sheet → no sentence
  - existing tests that assert the sentence (field on "Sheet 1" while "Sheet 2" exists)
    keep passing unchanged
- Slow / integration: none.
