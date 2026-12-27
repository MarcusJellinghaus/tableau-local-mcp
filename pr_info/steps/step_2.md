# Step 2: Relative date filter follows the manifest

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: tests first, then the
> code. One commit: tests, code, docs and passing checks. Step 1 is done.

## Goal

- `tableau_add_relative_date_filter` writes `period-type-v2` only when the manifest declares
  `ISO8601PeriodTypes` (or `ManifestByVersion`), else `period-type`. The entry is never added.
- The reader shows both forms.
- The check reports `period-type-v2` without its entry, once per worksheet, and no longer gives a
  schema false alarm for `period-type`.

## WHERE

- `src/tableau_local_mcp/checks/structure.py`, `checks/run.py`, `checks/report.py`
- `src/tableau_local_mcp/tools/filters_worksheet.py`: at 582 of 600 lines, keep the change to a
  few lines
- `src/tableau_local_mcp/describe/sheets.py`
- Docs: `src/tableau_local_mcp/schemas/README.md`, `docs/architecture/architecture.md`

## WHAT

`checks/structure.py`:

```python
_DATE_ENTRY = "ISO8601PeriodTypes"

def _declared(root: etree._Element, entry: str) -> bool:
    """Whether the (cleaned) root's manifest has <entry /> or <ManifestByVersion />."""

def _schema_copy(root: etree._Element) -> etree._Element:
    """A copy for the schema: the older forms the manifest asks for, renamed to the schema's."""

def date_filter_findings(root: etree._Element) -> list[Finding]:
    """period-type-v2 on a <filter> without ISO8601PeriodTypes: one finding per owner."""
```

`manifest_findings` switches to `_declared(root, _SORT_ENTRY)`, with the same behaviour.
`schema_findings` validates `_schema_copy(root)` and resolves error paths on that copy.

## HOW

- `checks/run.py`: add `*date_filter_findings(root)` after `*manifest_findings(root)`.
- `checks/report.py`: add the hint
  `HINTS["date-filter"] = "tableau_add_relative_date_filter on the same field"`.
- `filters_worksheet.py`:
  - import `_manifest_has` from `xml_order`;
  - replace `filt.set("period-type-v2", period)` with
    `filt.set("period-type-v2" if _manifest_has(root, "ISO8601PeriodTypes") else "period-type", period)`;
  - reword the `_PERIODS` comment to "-> the period value".
- `describe/sheets.py::_read_filter`: use
  `filt.get("period-type-v2") or filt.get("period-type") or "?"`.

## ALGORITHM

```
date_filter_findings(root):
    if _declared(root, _DATE_ENTRY): return []
    owners = dict.fromkeys(_owner(f) for f in root.iter("filter") if f.get("period-type-v2") is not None)
    return [Finding("problem", "date-filter", o, "period-type-v2 needs ISO8601PeriodTypes in the manifest") for o in owners]
_schema_copy(root):
    copy = deepcopy(root)
    if not _declared(copy, _DATE_ENTRY):
        for f in copy.iter("filter"):
            if "period-type" in f.attrib and "period-type-v2" not in f.attrib:
                f.set("period-type-v2", f.attrib.pop("period-type"))
    return copy
```

## DATA

- A `Finding` with kind `"date-filter"` and severity `"problem"`. The owner comes from `_owner`,
  e.g. `"worksheet 'Sheet 1'"`.
- The filter values are the same in both attributes (`year`, `quarter`, `month`, `week`, `day`).

## TESTS

Write first:

- **New `tests/checks/test_check_manifest.py`.** Uses `damage` (the unmodified 18.1 sample) and a
  helper that puts a relative date filter, with attribute `period-type` or `period-type-v2`, after
  `</datasource-dependencies>` of Sheet 1. Filter on `kind`, since other kinds (e.g. `filter`) may
  report the undeclared field.
  - `period-type`, no entry → no `schema` and no `date-filter` finding.
  - `period-type-v2`, no entry → exactly one `date-filter` finding, owner `worksheet 'Sheet 1'`.
    Two such filters on the sheet still give one.
  - `period-type-v2` with `<ISO8601PeriodTypes />` or `<ManifestByVersion />` added to the
    manifest → no `date-filter` and no `schema` finding.
  - `period-type` with `<ISO8601PeriodTypes />` → a `schema` finding: the copy is adjusted only
    when the entry is missing.
- **`tests/checks/test_check_hints.py`.** `test_date_filter`:
  - `_hinted("date-filter", tableau_add_relative_date_filter)`;
  - `_repaired(...)` on the damaged sample with a `period-type-v2` filter on column
    `[{DS}].[none:Order Date:qk]` (`DS` from `check_samples`), running the tool with
    `field_name="Order Date"`, `period_type="months"`, `range_type="current"`. The column must
    have the field and derivation the tool writes, so the tool replaces that filter; any other
    derivation leaves it in place and the `date-filter` finding stays.
- **New `tests/tools/test_manifest_forms.py`.** The tool on `damage()`:
  - Sheet 1's filter has `period-type='month'` and no `period-type-v2`;
  - `check_root` of the cached tree has no `schema` or `date-filter` finding;
  - parametrized over `<ISO8601PeriodTypes />` and `<ManifestByVersion />` added to the manifest:
    `period-type-v2='month'`, no `period-type`.
- **`tests/describe/test_describe_sheets.py`.** A filter with `period-type='month'` reads
  `relative date month, periods …`.

Change:

- `tests/tools/test_filters_worksheet.py::test_relative_date_writes_offsets`: `_twb` has no
  manifest → assert `period-type == "month"`. The absent attributes become `period-type-v2`,
  `range-type`, `range-n`.
- `tests/tools/test_sample_field_lookups.py::test_add_relative_date_filter`: the 26.3 sample keeps
  the 18.1 manifest, so the raw schema rejects `period-type`.
  - Don't use `_run_ok`. Run the tool, keep the connection assertion, and assert
    `period-type='month'`.
  - Assert that `check_root` of the cached tree has no `schema` or `date-filter` finding.
- Schema cases on `SCHEMA_TWB` (`<ManifestByVersion />`) keep `period-type-v2`: no change
  expected.

Docs:

- `schemas/README.md`, "Format 18.1": `period-type-v2` on a filter needs `<ISO8601PeriodTypes />`;
  without the entry Tableau opens the older `period-type`.
- `architecture.md`, the manifest bullet: the relative date filter writes `period-type-v2` only
  when the manifest declares it, else `period-type`, and never adds `ISO8601PeriodTypes`.

Slow or integration tests: none.
