# Step 4: LLM test case WS-11, show a hidden sheet

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) of issue
#115. Steps 1 to 3 are done. Write the setup test's expectations first, then add the case and
its setup. Run the project's checks. Make one commit for this step.

## WHERE

- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`
- `tests/test_llm_test_run.py`

## WHAT

- `LLM_TEST_PLAN.md`, table "WS: worksheets and chart types": new row after WS-10:

  ```
  | WS-11 | Sheet 1 in demo.twbx has no tab any more. Bring it back and save. | Setup: Sheet 1 hidden. Its window has no `hidden` attribute any more; nothing else changed | full | |
  ```

- Coverage table: add WS-11 to the rows "Overview" (`tableau_list_worksheets`) and "Change a
  sheet" (`tableau_modify_worksheet`).
- `llm_test_setups.py`: new setup function and entry `BEFORE["WS-11"]`:

  ```python
  def _hidden_sheet(folder: Path) -> None:
      """Hide Sheet 1: its window gets hidden='true'."""
  ```

## HOW

- Use `_rewrite(folder / "demo.twbx", change)`. `change` adds `hidden='true'` to the one
  `<window class='worksheet' … name='Sheet 1'>` start tag, e.g. with
  `re.subn(r"<window class='worksheet'", "<window class='worksheet' hidden='true'", xml, count=1)`.
  It raises `ValueError` when nothing was replaced, as `_net_total_on_new_sheet` does.
- If the sample's `Sheet 1` window already has a `hidden` attribute, or its start tag doesn't
  begin with `<window class='worksheet'`, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
def change(xml):
    new, count = re.subn(r"<window class='worksheet'", "<window class='worksheet' hidden='true'", xml, count=1)
    if count != 1: raise ValueError("no worksheet window in the sample")
    return new
_rewrite(folder / "demo.twbx", change)
```

## DATA

`BEFORE: dict[str, Callable[[Path], None]]` gets `"WS-11": _hidden_sheet`.

## TESTS

Write first:

- `tests/test_llm_test_run.py`, new test `test_hidden_sheet_setup_hides_sheet_1(tmp_path)`:
  `folder = _prepare("WS-11", tmp_path)`, parse `read_twb(folder / "demo.twbx")` with
  `etree.fromstring`, find the window by `class='worksheet'` and `get("name") == "Sheet 1"`,
  and assert `win.get("hidden") == "true"`.
- Existing tests in `tests/test_llm_test_run.py` pick up the new case:
  - `test_setups_belong_to_cases_that_ask_for_one`: the check text contains "Setup:".
  - `test_prepared_workbook_is_valid[WS-11]`: the prepared workbook passes `check_workbook`.
- No new test file.

Slow or integration tests: `tests/test_llm_test_run.py`. The LLM session itself is not run in
this step.
