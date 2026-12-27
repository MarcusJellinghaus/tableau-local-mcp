# Step 4: Density (`Heatmap`) declares its manifest entry

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`: tests first, then the
> code. One commit: tests, code, docs and passing checks. Steps 1 to 3 are done.

## Goal

- Writing `<mark class='Heatmap'/>` adds the manifest entry `<Heatmap />`, unless the manifest
  already has it or `<ManifestByVersion />`. There is no older form.
- The check reports a `Heatmap` mark without the entry, once per workbook.

## WHERE

- `src/tableau_local_mcp/xml_order.py`
- `src/tableau_local_mcp/tools/worksheets_create.py` (`tableau_create_worksheet`)
- `src/tableau_local_mcp/tools/worksheets_combo.py` (`tableau_create_combo_chart`)
- `src/tableau_local_mcp/tools/worksheets_modify.py` (`tableau_modify_worksheet`,
  `tableau_set_mark_type`)
- `src/tableau_local_mcp/checks/structure.py`, `checks/run.py`, `checks/report.py`
- Docs: `src/tableau_local_mcp/schemas/README.md`, `docs/architecture/architecture.md`,
  `tests/LLM_TEST_PLAN.md`

## WHAT

`xml_order.py`:

```python
def _declare_marks(root: etree._Element, *mark_classes: str) -> None:
    """Add <Heatmap /> to the manifest when one of the mark classes is Heatmap."""
```

`checks/structure.py`:

```python
def heatmap_findings(root: etree._Element) -> list[Finding]:
    """One finding when a <mark class='Heatmap'> exists and the manifest lacks Heatmap."""
```

## HOW

`xml_order.py` module docstring (extended in step 3): add `_declare_marks`.

Call `_declare_marks` after the mark class is final and written:
- `tableau_create_worksheet`: `_declare_marks(root, mark_class)`. Call it after `mark_class` may
  have become `Text` through `measure_filter`, e.g. right after `mark.set("class", mark_class)`.
- `tableau_create_combo_chart`: `_declare_marks(root, mark_1, mark_2)`.
- `tableau_modify_worksheet` and `tableau_set_mark_type`: `_declare_marks(root, mark_class)` right
  after `_set_mark_class(table, …)`.

In the checker:
- `checks/run.py`: add `*heatmap_findings(root)`.
- `checks/report.py`: `HINTS["heatmap"] = "tableau_set_mark_type with Density on a Density sheet"`.

## ALGORITHM

```
_declare_marks(root, *mark_classes):
    if "Heatmap" in mark_classes:
        _add_manifest_entry(root, "Heatmap")      # skips ManifestByVersion and an existing entry
heatmap_findings(root):
    if _declared(root, "Heatmap"): return []
    if any(m.get("class") == "Heatmap" for m in root.iter("mark")):
        return [Finding("problem", "heatmap", "workbook", "mark Heatmap (Density) needs Heatmap in the manifest")]
    return []
```

## DATA

- A `Finding` with kind `"heatmap"`, owner `"workbook"`, at most one.
- The manifest gets `<Heatmap />` in alphabetical position (`_add_manifest_entry`). A workbook
  without a manifest gets one.

## TESTS

Write first:

- **`tests/test_xml_order.py`.**
  - `_declare_marks(root, "Bar", "Heatmap")` adds `<Heatmap />`; a second call adds no second
    entry.
  - With `<ManifestByVersion />` nothing changes.
  - `_declare_marks(root, "Bar")` on a root without a manifest creates none.
- **`tests/checks/test_check_manifest.py`.**
  - The damaged sample with Sheet 1's mark class replaced by `Heatmap` (look up the exact
    `<mark class='…'` text in `sample_xml()`) → one `heatmap` finding, owner `workbook`, and no
    `schema` finding about it.
  - With `<Heatmap />` or `<ManifestByVersion />` added → none.
- **`tests/checks/test_check_hints.py`.** `test_heatmap`:
  - `_hinted("heatmap", tableau_set_mark_type)`;
  - `_repaired(...)` on that damaged sample with `mark_type="Density"` on Sheet 1.
- **`tests/tools/test_manifest_forms.py`.** On `damage()` (no `Heatmap` entry), each tool with
  Density writes `<Heatmap />` into the manifest, and `check_root` has no `heatmap` or `schema`
  finding:
  - `tableau_set_mark_type`;
  - `tableau_modify_worksheet` (`mark_type`);
  - `tableau_create_worksheet` (`mark_type="Density"`);
  - `tableau_create_combo_chart` (`measure_2_mark="Density"`).

  `tableau_create_worksheet` with `measure_filter` (mark replaced by Text) adds no entry.

Schema and reply cases on `SCHEMA_TWB` (`<ManifestByVersion />`) are unchanged.

Docs:

- `schemas/README.md`, "Format 18.1": `<mark class='Heatmap'/>` needs `<Heatmap />`. The tools add
  it, as Tableau's own save does.
- `architecture.md`:
  - the `xml_order.py` bullet lists `_declare_marks`;
  - the manifest bullet: `Heatmap` is the one entry these tools add.
- `tests/LLM_TEST_PLAN.md`:
  - new case `WS-12`, without setup, level `full`. Request: "Add a density chart of Amount by
    Region and Product to demo.twbx. Save." Check: "New sheet with mark `Heatmap` and the manifest
    entry `Heatmap`";
  - add `WS-12` to the coverage row that lists `tableau_set_mark_type` / the worksheet tools.

  If `tests/test_llm_test_run.py` checks the case list, keep it passing.

Slow or integration tests: none.
