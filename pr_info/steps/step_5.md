# Step 5: Texts — layout-tree description, snapshot, README, architecture

## WHERE

- `src/tableau_local_mcp/tools/dashboard_tree.py`: `BuildLayoutTreeInput.layout_tree` description
- `tests/description_snapshot.json` (regenerated)
- `README.md`: the `tableau_build_layout_tree` line
- `docs/architecture/architecture.md`: the `dashboard_sizing.py` bullet

Not touched: the text of `tableau_add_dashboard_object` (#245 replaces that tool).

## WHAT

- `layout_tree` description, the sentence on columns becomes, for example:
  "In a column, a text, filter or legend without a size keeps its own height, a
  container without a worksheet too, and a 'blank' without one takes only the room
  left;" — keep it short.
- `README.md`: "In a column, a text, title, filter, parameter control or legend
  without a size keeps its own height, and so does an inner container without a
  worksheet beside them; an unsized `blank` takes only the room that is left."
- `architecture.md`, `dashboard_sizing.py` bullet: beside such content, an unsized
  image or `horz`/`vert` without a sheet keeps its own height (`_OWN_HEIGHT`, never
  fixed, keeps its share as room for sized children), the last unsized blank or web
  page fills the rest (`_FILLS`), neighbouring unsized children aren't wrapped
  (`_free_runs`), and removing an own-height child doesn't free a worksheet
  (`_is_free`).

## HOW

Regenerate the snapshot: run `tests/test_tool_snapshot.py::test_descriptions_match_snapshot`
with `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}` (it writes the file and fails on
purpose), review the diff (only the `BuildLayoutTreeInput.layout_tree` entry may
change), then rerun without the variable.

Precondition: the tool texts stay under the limit of `tests/test_mcp_client.py`
(`TOOL_LIST_LIMIT`). If no wording of the clause fits, write one line to
`pr_info/.blocked.txt` and stop.

## ALGORITHM

None.

## DATA

None.

## TESTS

- No new tests; `tests/test_tool_snapshot.py` and `tests/test_mcp_client.py` guard
  the description and its length.
- Slow or integration tests: none.

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_5.md`. Implement step 5
> only: update the `layout_tree` description in
> `src/tableau_local_mcp/tools/dashboard_tree.py`, regenerate
> `tests/description_snapshot.json`, and update the sizing passages in `README.md`
> and `docs/architecture/architecture.md`. Leave `tableau_add_dashboard_object`'s
> text alone. Run the project's checks and the full test suite, then commit once.
