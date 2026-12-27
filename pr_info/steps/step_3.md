# Step 3: Sheet and window ids follow the manifest

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`: tests first, then the
> code. One commit: tests, code, docs and passing checks. Steps 1 and 2 are done.

## Goal

- A new `<simple-id>` is written only where the manifest declares it: on worksheets and
  dashboards `SheetIdentifierTracking`, on windows `WindowsPersistSimpleIdentifiers`
  (`ManifestByVersion` declares both). The entries are never added.
- The check reports an undeclared id and no longer gives a schema false alarm for a worksheet or
  dashboard without one.

## WHERE

- `src/tableau_local_mcp/xml_order.py`
- `src/tableau_local_mcp/worksheet_xml.py`: `_new_uuid` moves out; `_worksheet_window`; the module
  docstring drops "uuid"
- `src/tableau_local_mcp/tools/worksheets_create.py`: create and duplicate
- `src/tableau_local_mcp/tools/worksheets_combo.py`
- `src/tableau_local_mcp/tools/dashboards.py`: dashboard and its window
- `src/tableau_local_mcp/checks/structure.py`, `checks/run.py`
- Docs: `src/tableau_local_mcp/schemas/README.md`, `docs/architecture/architecture.md`

## WHAT

`xml_order.py`:

```python
_SHEET_IDS = "SheetIdentifierTracking"         # ids on worksheets and dashboards
_WINDOW_IDS = "WindowsPersistSimpleIdentifiers"  # ids on windows

def _new_uuid() -> str: ...                    # moved unchanged from worksheet_xml.py

def _add_simple_id(root: etree._Element, parent: etree._Element, entry: str) -> None:
    """Append <simple-id uuid=…> to parent when the manifest declares entry; else nothing."""
```

`checks/structure.py`:

```python
_ID_ENTRIES = {
    "SheetIdentifierTracking": ("worksheets/worksheet/simple-id", "dashboards/dashboard/simple-id"),
    "WindowsPersistSimpleIdentifiers": ("windows/window/simple-id",),
}

def simple_id_findings(root: etree._Element) -> list[Finding]:
    """One finding per id entry the manifest lacks while such ids exist."""
```

`_schema_copy` (from step 2) also adds placeholder ids.

## HOW

- `xml_order.py` module docstring: say what the module now holds. Child element order and
  inserting children at their place, as before, plus the manifest helpers and `<simple-id>`
  generation (`_new_uuid`, `_add_simple_id`, `_SHEET_IDS`, `_WINDOW_IDS`). Step 4 adds
  `_declare_marks` and extends the docstring with it.

- Move `_new_uuid` with the refactoring tool (`move_symbol`), so the imports in
  `worksheets_create.py` and `worksheets_combo.py` follow.
- Writers (each line replaces the existing `<simple-id>` code):
  - `worksheet_xml._worksheet_window`: `_add_simple_id(root, win, _WINDOW_IDS)`; its docstring
    says the id comes only when declared.
  - `tableau_create_worksheet`: `_add_simple_id(root, ws, _SHEET_IDS)`.
  - `tableau_create_combo_chart`: `_add_simple_id(root, ws, _SHEET_IDS)`.
  - `tableau_create_dashboard`: `_add_simple_id(root, dash, _SHEET_IDS)` and
    `_add_simple_id(root, win, _WINDOW_IDS)`. Remove both inline `import uuid` blocks and the
    outdated comment about the window's simple-id.
  - `tableau_duplicate_worksheet`: an id the copied worksheet or window already has gets
    `_new_uuid()`. A copied window without one stays without one: remove the `SubElement`
    fallback.
- Positions are unchanged: `<simple-id>` is the last child of a worksheet, dashboard and window,
  and each writer calls the helper after that element's other children exist.
- `checks/run.py`: add `*simple_id_findings(root)`.
- `checks/report.py`: no hint, since no tool removes an id.

## ALGORITHM

```
_add_simple_id(root, parent, entry):
    if _manifest_has(root, entry):
        etree.SubElement(parent, "simple-id").set("uuid", _new_uuid())
simple_id_findings(root):
    [Finding("problem", "simple-id", "workbook", f"<simple-id> needs {entry} in the manifest")
     for entry, paths in _ID_ENTRIES.items()
     if not _declared(root, entry) and any(root.find(p) is not None for p in paths)]
_schema_copy, added:
    if not _declared(copy, "SheetIdentifierTracking"):
        sheets = copy.findall("worksheets/worksheet") + copy.findall("dashboards/dashboard")
        for n, sheet in enumerate(s for s in sheets if s.find("simple-id") is None):
            etree.SubElement(sheet, "simple-id", uuid=f"{{00000000-0000-4000-8000-{n:012d}}}")
```

## DATA

- A `Finding` with kind `"simple-id"`, owner `"workbook"`, at most two per workbook.
- Placeholders are numbered because the schema requires unique ids. They are fixed, so a file and
  its tree in memory give the same findings.
- Windows get no placeholder: the schema doesn't require their id.

## TESTS

Write first:

- **`tests/test_xml_order.py`.** `_add_simple_id(root, parent, "SheetIdentifierTracking")` adds an
  id matching `\{[0-9A-F-]{36}\}`:
  - with `<SheetIdentifierTracking />`, `<ManifestByVersion />` or the `true`-prefixed entry → id;
  - with no manifest, or with only `<WindowsPersistSimpleIdentifiers />` → no id.
- **`tests/test_worksheet_xml.py::test_worksheet_window_creates_full_window`.** The root has no
  manifest → assert no `<simple-id>`. Add one test: with `<ManifestByVersion />` the new window has
  one.
- **`tests/check_samples.py`** (shared test material, next to `write_sample` / `sample_xml`):
  a helper `write_undeclared_sample(path: Path) -> Path` writes an undeclared 18.1 sample: the
  sample XML with both id entries and every `<simple-id … />` removed by `re.sub`, saved with
  `write_sample`. `tests/checks/test_check_manifest.py` and `tests/tools/test_manifest_forms.py`
  both import it from there; no test module imports another.
- **`tests/checks/test_check_manifest.py`.** Uses `write_undeclared_sample`.
  - The undeclared sample is clean: `check_file(path) == []`. This is the regression for the
    schema false alarm.
  - Only `<SheetIdentifierTracking />` removed (ids stay) → one `simple-id` finding naming
    `SheetIdentifierTracking`.
  - Only `<WindowsPersistSimpleIdentifiers />` removed → one finding naming that entry.
  - The unmodified sample has no `simple-id` finding.
- **`tests/checks/test_check_hints.py`.** Add `"simple-id"` to the parametrization of
  `test_zone_and_window_have_no_hint`.
- **`tests/tools/test_manifest_forms.py`.** On the undeclared sample (`write_undeclared_sample`
  from `check_samples`), run:
  - `tableau_create_worksheet`, `tableau_duplicate_worksheet`, `tableau_create_combo_chart`;
  - `tableau_create_dashboard` with Sheet 1.

  Then the cached tree has no `<simple-id>` at all, and `check_root` has no `schema` or
  `simple-id` finding. On the unmodified sample (both entries declared), the new worksheet,
  dashboard and their windows each have an id.

Change:

- Tests that the missing ids break. Find them in two searches:
  - tool tests that call `schema_errors` (the raw 26.3 schema, which requires `<simple-id>` on
    worksheets and dashboards) after `tableau_create_worksheet`, `tableau_duplicate_worksheet`,
    `tableau_create_combo_chart` or `tableau_create_dashboard` on a workbook without a manifest:
    `MINIMAL_TWB`, `RICH_TWB` (`twb_path`, `rich_twbx_path`) or a file's own `_twb` helper;
  - tests that look up a `<simple-id>` of a new worksheet, dashboard or window in such a
    workbook.
- Found that way at planning time:
  - `tests/test_worksheet_xml.py::test_worksheet_window_creates_full_window` (root without a
    manifest): assert no `<simple-id>`, as listed under "Write first".
  - No test calls `schema_errors` after creating a sheet in a workbook without a manifest. The
    tests that do (`test_schemas.py`, `tools/test_dashboards.py`, `test_dashboard_layout.py`,
    `test_dashboard_title.py`, `test_dashboard_tree.py`, `test_actions.py`,
    `test_action_refs.py`, `test_sheet_thumbnails.py`, `test_titles_and_texts.py`,
    `test_worksheets_modify.py`) use `sheet_workbook` / `SCHEMA_TWB` or `BASE_TWB`
    (`<ManifestByVersion />`), or `sample` (`test_sample_fields.py`, both id entries declared).
    They keep their ids and need no change. The same holds for
    `test_duplicate_gets_its_own_uuids`.
- If the implementation finds another test of the first kind, change it:
  - when the test is about the tool's output, not the ids: give its workbook
    `<document-format-change-manifest><ManifestByVersion /></document-format-change-manifest>`
    (as `test_sorts.py` does), so the ids are still written and `schema_errors` stays;
  - when the test is about an undeclared workbook: replace `schema_errors` with `check_root` /
    `check_file` and assert no `schema` or `simple-id` finding, as the new tests in
    `test_manifest_forms.py` do.
- A test of the second kind expects no id.

Docs:

- `schemas/README.md`, "Format 18.1":
  - `<simple-id>` on worksheets and dashboards needs `<SheetIdentifierTracking />`, on windows
    `<WindowsPersistSimpleIdentifiers />`; each works alone;
  - a file without the entries and without any id opens.
- `architecture.md`:
  - the `xml_order.py` bullet lists `_new_uuid` and `_add_simple_id`;
  - the manifest bullet says that ids are written only where declared and that the two entries
    are never added.

Slow or integration tests: none.
