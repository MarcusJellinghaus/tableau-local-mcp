# Step 2: `tableau_add_sort` adds `<SortTagCleanup />` to the manifest

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Step 1 (the checker rule) is done. Write the tests first, then the code and the docs, then run
the project's checks. Finish with one commit.

## WHERE

- `src/tableau_local_mcp/xml_order.py`: two new helpers
- `src/tableau_local_mcp/tools/sorts.py`: call them in `tableau_add_sort`
- `tests/tools/test_sorts.py`: new tests
- `src/tableau_local_mcp/schemas/README.md`, `docs/architecture/architecture.md`: docs

## WHAT

```python
_MANIFEST = "document-format-change-manifest"


def _manifest_has(root: etree._Element, name: str) -> bool:
    """Tell whether the workbook's manifest declares the feature ``name``.

    Only the manifest that is a direct child of the root counts, and only the plain
    name, not a prefixed ``_.fcp.`` form. ``<ManifestByVersion />`` declares every
    feature.
    """


def _add_manifest_entry(root: etree._Element, name: str) -> None:
    """Add ``<name />`` to the workbook's manifest, once, in alphabetical position.

    A workbook without a manifest gets one at its place in ``_WORKBOOK_ORDER``.
    Nothing changes when ``_manifest_has`` is already true.
    """
```

## HOW

- `xml_order.py`: put the helpers after `_insert_in_ds_order`. They use `_insert_in_order` and
  `_WORKBOOK_ORDER`.
- `sorts.py`: import `_manifest_has` and `_add_manifest_entry` from `tableau_local_mcp.xml_order`.
  In `tableau_add_sort`, after the `sort_type` branches (all input checks done) and before
  `view = table.find("view")`:

  ```python
  if not _manifest_has(root, "SortTagCleanup"):
      _add_manifest_entry(root, "SortTagCleanup")
  ```

  Step 3 adds the refusal inside this branch. Add a sentence to the docstring: the workbook's
  manifest gets `<SortTagCleanup />`, which Tableau needs to open the new sort elements. The tool
  `description=` stays unchanged.

## ALGORITHM

```
_manifest_has:
    manifest = root.find(_MANIFEST)
    return manifest is not None and any(c.tag in (name, "ManifestByVersion") for c in manifest)
_add_manifest_entry:
    if _manifest_has(root, name): return
    manifest = root.find(_MANIFEST) or _insert_in_order(root, _MANIFEST, _WORKBOOK_ORDER)
    later = [i for i, c in enumerate(manifest) if isinstance(c.tag, str) and c.tag > name]
    manifest.insert(later[0] if later else len(manifest), etree.Element(name))
```

Use an explicit `is None` test instead of `or`: an empty lxml element is falsy.

## DATA

Both helpers change or read the tree in place. `_manifest_has` returns `bool`;
`_add_manifest_entry` returns `None`.

## TESTS

In `tests/tools/test_sorts.py`:

- `test_sort_on_18_1_sample_declares_the_new_format`, parametrized over the three sort types:
  - `natural`
  - `field` with `sort_by_field="Amount"`
  - `manual` with `manual_order=["b", "a"]`

  How:
  - Copy `SAMPLE` (`from llm_test_setups import SAMPLE`) unmodified to `tmp_path / "demo.twbx"`.
    Don't use the `sample` fixture: it changes the version to 26.3.
  - Run the sort on `Sheet 1`, field `Product`, twice.

  Assert:
  - the root manifest's tags contain `SortTagCleanup` exactly once
  - the tags are in sorted order (the sample's manifest is alphabetical)
  - after saving with `tableau_save_workbook` (`create_backup=False`, as in
    `tests/tools/test_calc_field_formulas.py`), `check_workbook(path, SAMPLE) == []`

  This covers the 18.1 regression, two sorts in a row, and an entry already there.
- `test_manifest_by_version_is_left_unchanged`: `_twb("")` with
  `<document-format-change-manifest><ManifestByVersion /></document-format-change-manifest>`
  inserted after `<workbook version='18.1'>`. After `_add`, `etree.tostring` of the manifest
  equals its value before.
- `test_workbook_without_manifest_gets_one`: `_twb("")` has no manifest. After `_add`, the root's
  first child is the manifest and its children's tags are `["SortTagCleanup"]`.

Slow or integration tests: none.

## Docs

- `src/tableau_local_mcp/schemas/README.md`, limit "Format 18.1": replace the sentence with
  "probably". The schemas don't show which attributes and elements an 18.1 workbook accepts:
  Tableau refuses an 18.1 file using a 26.x name its `<document-format-change-manifest>` doesn't
  declare. Example, confirmed in Tableau: `<computed-sort>`, `<natural-sort>` and `<manual-sort>`
  need `<SortTagCleanup />`; with the entry the file opens, and the old `<sort>` is refused. The
  bundled XSDs accept any manifest content, so they can't catch this.
- `docs/architecture/architecture.md`:
  - In the `xml_order.py` bullet, add the manifest helpers `_manifest_has` and
    `_add_manifest_entry`.
  - In the rules list (near "Filters and sorts in a worksheet's `<view>`"), add a line: a feature
    entry in the workbook's `<document-format-change-manifest>` goes in through
    `_add_manifest_entry`: once, in alphabetical order, and not at all when the manifest has
    `<ManifestByVersion />`.
