# Step 3: refuse a sort while old-format sorts are in the workbook

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Steps 1 and 2 are done: `tableau_add_sort` already adds `<SortTagCleanup />` through
`_manifest_has` / `_add_manifest_entry`. Write the tests first, then the code, then run the
project's checks. Finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/sorts.py`: new function `_refuse_old_sorts`, called in
  `tableau_add_sort`
- `tests/tools/test_sorts.py`: new tests

## WHAT

```python
def _refuse_old_sorts(
    root: etree._Element, ws: etree._Element, qualified: str
) -> None:
    """Refuse a new sort while the workbook holds sorts in the old ``<sort>`` format.

    Tableau opens a workbook with one sort format only. Old sorts are direct ``<sort>``
    children of a worksheet's ``table/view`` and of a datasource's ``<default-sorts>``;
    any other ``<sort>`` (e.g. in a ``<table-calc>``) is another element. A sort on
    ``qualified`` in ``ws``'s own view doesn't count: the new sort replaces it.

    Raises:
        ToolFailure: If an old sort is found; the message names its sheets and
            datasources.
    """
```

## HOW

Inside the step 2 branch of `tableau_add_sort`, before the entry is added:

```python
if not _manifest_has(root, "SortTagCleanup"):
    _refuse_old_sorts(root, ws, qualified)
    _add_manifest_entry(root, "SortTagCleanup")
```

- The branch stays before `view = table.find("view")`, so the view is unchanged when the call is
  refused.
- "Same column" is `sort.get("column") == qualified`, the comparison the replacement loop already
  uses. An old sort on the same field with another derivation still causes the refusal.
- Add the refusal to the docstring's `Raises`.

## ALGORITHM

```
sheets = [w.get("name") for w in root.findall("worksheets/worksheet")
          if any(not (w is ws and s.get("column") == qualified)
                 for s in w.findall("table/view/sort"))]
sources = [d.get("caption") or d.get("name")
           for d in root.findall("datasources/datasource") if d.find("default-sorts/sort") is not None]
if not sheets and not sources: return
raise ToolFailure(one message built from the two parts below)
```

## DATA

The message has fixed parts so the tests can match them. Names are quoted with `'` and joined
with `, `, in document order:

```
This workbook already has sorts in the old format, and Tableau opens only one format per workbook.
Old sorts on sheets 'Sheet 2': remove them with tableau_remove_sort first.
Old default sorts in datasource 'Orders': no tool removes them.
```

The first line is always there. The sheet line and the datasource line each appear only when
they have names. The datasource line never names `tableau_remove_sort`.

## TESTS

In `tests/tools/test_sorts.py`:

- `test_old_sort_elsewhere_is_refused`, parametrized:
  - **other sheet:** `_twb("")` with a second worksheet `Sheet 2` holding
    `<sort class='computed' column='[{_DS}].[none:Category:nk]' direction='ASC' />` in its view.
    Expect `'Sheet 2'` and `tableau_remove_sort` in the message.
  - **same view, same field, other derivation:** `_twb` with
    `<sort class='natural' column='[{_DS}].[attr:Region:nk]' direction='ASC' />`. Expect
    `'Sheet 1'` and `tableau_remove_sort`.
  - **default sorts:** `_twb("")` with
    `<default-sorts><sort class='natural' column='[Region]' direction='ASC' /></default-sorts>`
    after the datasource's columns. Expect `'Orders'`, and assert `tableau_remove_sort` is not
    in the message.

  Each case:
  - sorts `Region` on `Sheet 1`
  - expects `ToolFailure`
  - takes the "before" snapshot with `etree.tostring(_parse_workbook(str(path)).getroot())`
    (`from tableau_local_mcp.workbook_io import _parse_workbook`, as
    `tests/tools/test_dashboards.py` does). `state.context.workbooks[...]` is only filled on the
    first parse, so reading it before the call raises `KeyError`.
  - asserts `etree.tostring` of the cached workbook (`state.context.workbooks[...]`) after the
    call equals that snapshot

  This assertion is a smoke check only: `_parse_workbook_for_edit` edits a deep copy and stores
  it only on success, so it can't catch the entry being added before the refusal. The order
  rule is covered by placing the manifest branch before `view = table.find("view")`.
- `test_old_sort_elsewhere_with_declared_manifest_is_allowed`, parametrized over the manifest
  `<document-format-change-manifest><ManifestByVersion /></document-format-change-manifest>` and
  `<document-format-change-manifest><SortTagCleanup /></document-format-change-manifest>`,
  inserted after `<workbook version='18.1'>`. The workbook also has the **other sheet** case's
  `Sheet 2` with its old `<sort class='computed' …/>`. Sorting `Region` on `Sheet 1` succeeds
  (reply starts with `Added`), and `etree.tostring` of the manifest is unchanged. This catches a
  `_refuse_old_sorts` call outside the `_manifest_has` branch (decision 3, entry already there).
- `test_old_sort_on_the_same_column_is_replaced`: `_twb` with
  `<sort class='natural' column='[{_DS}].[none:Region:nk]' direction='ASC' />`. After `_add`:
  - the reply starts with `Replaced`
  - the only sort element is `natural-sort`
  - the manifest has `SortTagCleanup`
- `test_sort_inside_table_calc_is_no_old_sort`: the `<table-calc><sort …/></table-calc>` view
  from `test_remove_all_keeps_sort_inside_table_calc`. `_add` works and the manifest has
  `SortTagCleanup`.

Slow or integration tests: none.
