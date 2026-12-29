# Step 4: Describe the rule in the shelf inputs and the docs

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py`: `CreateWorksheetInput.rows`
  (`cols` already says "Same format as rows")
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `ModifyWorksheetInput.add_rows`,
  `add_cols`; `ReorderShelvesInput.rows`, `cols`
- `src/tableau_local_mcp/worksheet_view.py`: docstring of `_shelf`
- `docs/architecture/architecture.md`: the line on `_shelf` ("stored nesting ` / `,
  crossing ` * ` and parentheses") gets ` + ` (side by side, one axis each)
- `tests/description_snapshot.json`

## WHAT

State the rule once per tool, briefly; all tool texts share `TOOL_LIST_LIMIT`
(`tests/test_mcp_client.py`, about 85,570 of 88,000 used; #236, #237 and #243 need room
too). Suggested texts:

- create `rows`: "Fields for the Rows shelf: display names ('Sales', 'Category') or
  qualified refs ('[sum:Sales:qk]'). Neighbouring continuous fields get one axis each
  (A + B), others nest: ['Region', 'Category'] is Region / Category."
- modify `add_rows`: "Field names to ADD to Rows shelf. Continuous ones after a continuous
  last field get one axis each (+), others nest (/)"; `add_cols`: "Field names to ADD to
  Columns shelf, combined as add_rows"
- reorder `rows`: "New ordered list of fields for Rows shelf (e.g., ['Category',
  'Sub-Category']). Neighbouring continuous fields get one axis each (+), others nest
  (/)"; `cols`: keep its example and add ", combined as rows"

## HOW

- Regenerate `tests/description_snapshot.json` the way `tests/test_tool_snapshot.py`
  describes (or edit the five entries by hand).
- Don't raise `TOOL_LIST_LIMIT`. If the limit test fails, shorten the new texts. If it
  still fails, write one line to `pr_info/.blocked.txt` and stop.
- `worksheets_modify.py` stays at 600 lines or fewer; if not, shorten the description
  strings, else write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None.

## DATA

None.

## TESTS

- `tests/test_tool_snapshot.py` (description snapshot) and `tests/test_mcp_client.py`
  (`TOOL_LIST_LIMIT`) pass with the updated snapshot.
- Slow or integration tests: `tests/test_mcp_client.py` starts the server as a client
  does.

## LLM prompt

Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`. Implement step 4 only:
state the shelf rule once per tool in the shelf input descriptions of create, modify and
reorder, update the `_shelf` docstring and `docs/architecture/architecture.md`, and
update `tests/description_snapshot.json`. Stay within `TOOL_LIST_LIMIT` without raising
it. Run the project's checks and make one commit.
