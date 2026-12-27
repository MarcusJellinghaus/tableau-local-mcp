# Summary: declare the new sort format in the manifest (#176)

## Problem

`tableau_add_sort` writes `<computed-sort>`, `<natural-sort>` or `<manual-sort>`. Tableau opens
those in an 18.1 workbook only if the workbook's root `<document-format-change-manifest>` lists
`<SortTagCleanup />`. Nothing in `src/` writes that entry, so Tableau refuses the saved file
(error D2E8DA72), and `tests/workbook_check.py` doesn't notice. Once the entry is there, Tableau
refuses the old `<sort>` element, so a workbook can use only one of the two formats.

## Approach (KISS)

One branch in `tableau_add_sort`, after all input checks and before the view is changed:

```python
if not _manifest_has(root, "SortTagCleanup"):   # the entry, or <ManifestByVersion />
    _refuse_old_sorts(root, ws, qualified)  # ToolFailure, workbook unchanged
    _add_manifest_entry(root, "SortTagCleanup")
```

Nothing that comes after this branch can fail, so a failed call leaves the workbook unchanged.

## Architectural / design changes

- **New manifest helpers in `xml_order.py`**, generic and keyed by entry name, so follow-up
  issues (relative date filters, `<simple-id>`) can reuse them:
  - `_manifest_has(root, name)`: true if the manifest that is a direct child of the root has a
    plain `name` child or `<ManifestByVersion />`. Prefixed `_.fcp.` forms don't count.
  - `_add_manifest_entry(root, name)`: idempotent. If the manifest is missing, it creates it at
    its place in `_WORKBOOK_ORDER`. The entry goes in plain, case-sensitive alphabetical
    position.
- **Old-sort refusal in `tools/sorts.py`** (`_refuse_old_sorts`). These count as old sorts:
  - direct `<sort>` children of a worksheet's `table/view`
  - direct `<sort>` children of a top-level datasource's `<default-sorts>`

  A `<sort>` in the target view with the same full column reference doesn't count, because this
  call replaces it. Every other `<sort>` (in `<table-calc>`, subqueries) is ignored. No
  conversion of old sorts.
- **New checker rule in `tests/workbook_check.py`** (`_manifest_problems`). If any new-format
  sort tag (`computed-sort`, `manual-sort`, `natural-sort`, `alphabetic-sort`) is in the workbook
  and the root manifest has neither `SortTagCleanup` nor `ManifestByVersion`, it reports one
  message. The checker keeps its own constants and doesn't import from `src/`.
- **Unchanged:**
  - `tableau_remove_sort`: the entry stays after the last sort is removed.
  - Tool descriptions: `tests/tool_snapshot.json` stays unchanged.
  - Replies: `tests/reply_snapshot.json` stays unchanged, because the schema cases use
    `ManifestByVersion`.
  - Workbooks saved earlier get no repair.

## Files

| File | Change |
|---|---|
| `tests/workbook_check.py` | modify: `_manifest_problems`, wired into `check_workbook` |
| `tests/test_workbook_check.py` | modify: tests for the new rule |
| `src/tableau_local_mcp/xml_order.py` | modify: `_manifest_has`, `_add_manifest_entry` |
| `src/tableau_local_mcp/tools/sorts.py` | modify: manifest branch, `_refuse_old_sorts` |
| `tests/tools/test_sorts.py` | modify: manifest and refusal tests |
| `src/tableau_local_mcp/schemas/README.md` | modify: "Format 18.1" limit |
| `docs/architecture/architecture.md` | modify: `xml_order.py` line, insertion rules |

No new modules or folders.

## Steps

1. Checker rule in `tests/workbook_check.py`.
2. Manifest helpers and the manifest entry in `tableau_add_sort`, plus docs.
3. Refusal of old-format sorts in `tableau_add_sort`.
