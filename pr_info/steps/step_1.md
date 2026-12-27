# Step 1: checker reports new-format sorts without a manifest entry

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the tests first, then the code, then run the project's checks. Finish with one commit.

## WHERE

- `tests/workbook_check.py`: new function `_manifest_problems`, called in `check_workbook`
- `tests/test_workbook_check.py`: new tests

## WHAT

```python
# Sort tags of the new format; Tableau opens them only when the manifest declares them
_NEW_SORT_TAGS = ("computed-sort", "manual-sort", "natural-sort", "alphabetic-sort")
_SORT_ENTRY = "SortTagCleanup"
_ALL_ENTRIES = "ManifestByVersion"


def _manifest_problems(root: etree._Element) -> list[str]:
    """New-format sorts need SortTagCleanup (or ManifestByVersion) in the workbook's manifest."""
```

## HOW

- Keep `tests/workbook_check.py` free of imports from `src/`; it has its own constants.
- In `check_workbook`, add `problems += _manifest_problems(root)` next to the other rules.
- Don't add a rule for the reverse case (entry present, old `<sort>`).

## ALGORITHM

```
manifest = root.find("document-format-change-manifest")   # direct child only
entries = {child.tag for child in manifest} if manifest is not None else set()
if entries & {_SORT_ENTRY, _ALL_ENTRIES}: return []
found = sorted({e.tag for e in root.iter(*_NEW_SORT_TAGS)})
if not found: return []
return [f"manifest: {_SORT_ENTRY} missing, needed by {', '.join(found)}"]
```

## DATA

The function returns a list with zero or one message per workbook, never one message per sort
element.

## TESTS

In `tests/test_workbook_check.py`, using the existing `damage` fixture. The sample is 18.1, its
manifest has no `SortTagCleanup`, and it has no sorts.

- `test_new_sort_format_without_manifest_entry_is_found`, parametrized over the four tags.
  - Insert e.g. `<{tag} column='[{DS}].[none:Product:nk]' direction='ASC' />` into Sheet 1's
    view, after its `</datasource-dependencies>`.
  - Assert exactly one problem starts with `manifest: SortTagCleanup missing` and names the tag.
- One case with two different tags in the workbook → still exactly one manifest message.
- `test_new_sort_format_with_manifest_entry_is_clean`, parametrized over adding
  `<SortTagCleanup />` or `<ManifestByVersion />` into the manifest (replace
  `<document-format-change-manifest>`). Assert no message starts with `manifest:`. Use that
  prefix rather than `== []`, in case the schema check reports something else for the inserted
  element.

Slow or integration tests: none.
