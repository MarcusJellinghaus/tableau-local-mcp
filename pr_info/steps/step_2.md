# Step 2: sort cases on an 18.1 workbook without ManifestByVersion

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Add an 18.1 entry to `SCHEMA_FILES`, a `prepare` variant of `BASE_TWB` with version 18.1 and
without `<ManifestByVersion />`, and two `tableau_add_sort` cases on it in `cases_filters.py`.
Regenerate the reply snapshot. No production code changes. Finish with one commit: tests and
checks passing.

## WHERE

- `tests/conftest.py` (modify `SCHEMA_FILES`)
- `tests/schema_cases/cases_filters.py` (modify; not `cases_datasource.py`, which has 598 lines)
- `tests/reply_snapshot.json` (regenerated)

## WHAT

```python
# conftest.py
SCHEMA_FILES = {
    "18.1": "twb_2026.3.0.xsd",  # the schema the checker uses for 18.1 too
    "26.1": ..., "26.2": ..., "26.3": ...,
}

# cases_filters.py
def _old_manifest(twb: str) -> str:
    """Return the workbook as version 18.1 without <ManifestByVersion />.

    So the sort rule applies: new-format sorts need SortTagCleanup in the manifest.
    """

_MANIFEST_SORT = "/workbook/document-format-change-manifest/SortTagCleanup"
```

Two cases, appended to `CASES` next to the existing `add_sort-*` cases:

| Id | Args | xpath |
|---|---|---|
| `add_sort-natural_18_1` | `{"worksheet_name": "Sheet 1", "field_name": "Region", "direction": "DESC"}` | `_MANIFEST_SORT` |
| `add_sort-computed_18_1` | `{"worksheet_name": "Sheet 1", "field_name": "Region", "sort_type": "field", "sort_by_field": "Amount"}` | `_MANIFEST_SORT` |

Both with `prepare=_old_manifest`. Reuse the args of `_REGION_SORT` and `_AMOUNT_SORT`
(`_REGION_SORT[2]`, `_AMOUNT_SORT[2]`) instead of repeating the dicts.

## HOW

- `_old_manifest`: `twb.replace("version='26.3'", "version='18.1'")` (this also covers
  `original-version` and the datasources), then
  `_replace_once(..., "<ManifestByVersion />", "")`. `_replace_once` is already imported.
- `schema_errors` picks the XSD by the workbook's `version`; without the 18.1 entry it raises
  `KeyError`.
- Snapshot: run the snapshot test once with `env_vars={"UPDATE_REPLY_SNAPSHOT": "1"}` (it
  fails on purpose after writing), check that the diff adds only the two new ids, then run it
  again without the variable.

## ALGORITHM

none (data only)

## DATA

Two new `Case` objects in `cases_filters.CASES`; two new keys in `reply_snapshot.json`.

## TESTS

- Exercised: `tests/schema_cases/test_schema_cases.py` (the two new cases, with the checker of
  step 1), `tests/schema_cases/test_reply_snapshot.py`, `tests/test_tool_labels.py`
  (idempotency loops over `CASES`).
- Slow or integration tests: none.
- Precondition: after the call the schema accepts the 18.1 workbook and the checker adds no
  finding (the sort tool writes `SortTagCleanup`). If either fails, write one line to
  `pr_info/.blocked.txt` naming the case id and the first error, and stop.
- Precondition: `test_reply_size_budget` still passes with the new replies. If it fails, write
  one line to `pr_info/.blocked.txt` with the measured mean and maximum, and stop.
