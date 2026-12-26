# Step 2: Server instructions; the reminder leaves the tool descriptions

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 2 only: the server sends
instructions that carry the save hint, and no tool description except that of
`tableau_save_workbook` mentions `tableau_save_workbook` any more. Replies stay unchanged in this
step. One commit.

## WHERE

- `src/tableau_local_mcp/app.py`: `INSTRUCTIONS`, passed to `TableauFastMCP`
- The 20 tool docstrings with a sentence like "Call tableau_save_workbook afterwards to persist."
  in `tools/actions.py`, `calc_fields.py`, `field_organization.py`, `filters_datasource.py`,
  `filters_worksheet.py`, `formatting.py`, `groups_bins.py`, `parameters.py`, `sets.py`,
  `tooltips.py`, `workbook.py`, `worksheets_create.py`, `worksheets_manage.py`
- `tests/test_instructions.py` (new)

## WHAT

```python
# app.py
INSTRUCTIONS = (
    "Design and improve Tableau dashboards in local workbook files, the way a person does in "
    "Tableau. Look at data only as far as the design needs it. "
    "Edits stay in memory until tableau_save_workbook writes them. "
    "Files must lie in the project folder. "
    "Close the workbook in Tableau before editing it. "
    "Start with tableau_read_workbook_structure for .twb and .twbx, and with "
    "tableau_list_hyper_tables for .hyper, which the first tool does not accept."
)
mcp = TableauFastMCP("tableau_local_mcp", instructions=INSTRUCTIONS)
```

The first two sentences are the mission statement from #124, word for word. Keep the text one
short paragraph.

## HOW

- `FastMCP.__init__` accepts `instructions`; `TableauFastMCP` doesn't override `__init__`.
- Remove only the reminder sentence from each docstring. Where it shares a line with other text
  (for example `actions.py` "are checked before the workbook changes. Call tableau_save_workbook"),
  keep the other text and rewrap.
- Find them with a search for `tableau_save_workbook` in `src/tableau_local_mcp/tools/`. Reply
  strings (`**Important:** Call …`, `Call tableau_save_workbook to persist.`) stay in this step.

## ALGORITHM

none

## DATA

`InitializeResult.instructions == INSTRUCTIONS`.

## TESTS

`tests/test_instructions.py`:

- `test_instructions_are_sent`: open an in-memory session (`create_connected_server_and_client_session(app.mcp)`),
  read the initialize result's `instructions`. It starts with the mission statement and contains
  `tableau_save_workbook`, `tableau_read_workbook_structure` and `tableau_list_hyper_tables`.
  Probe first whether a second `session.initialize()` returns the result. If not, read it from
  `app.mcp._mcp_server.create_initialization_options().instructions`.
- `test_no_description_mentions_saving`: through `app.mcp.list_tools()`, every tool except
  `tableau_save_workbook` has a description without `tableau_save_workbook`.

Existing: `tests/test_mcp_client.py` (`test_tool_list_size_budget` still passes; the size drops).
`tests/tool_snapshot.json` holds no descriptions and stays unchanged.

Slow or integration tests: none
