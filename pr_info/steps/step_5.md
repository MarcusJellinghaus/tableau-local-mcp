# Step 5: LLM test case SET-07

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md` only.
> Add case SET-07 to `tests/LLM_TEST_PLAN.md` and its setup to `tests/llm_test_setups.py`.
> Run the project's checks and make one commit.

## WHERE

- `tests/llm_test_setups.py`
- `tests/LLM_TEST_PLAN.md`

## WHAT

```python
_CORE_MARKETS: str  # the handwritten <group> of the set, members West and North

def _set_on_sheet(folder: Path) -> None:
    """Add the set "Core markets" with West and North, and show it on Sheet 1."""
```

`BEFORE["SET-07"] = _set_on_sheet`

## HOW

- Write the set as Tableau does: a `<group>` with:
  - `caption='Core markets'`, `name='[Core markets]'`, `name-style='unqualified'`
  - `user:ui-builder='filter-group'`
  - a `union` holding two `member` groupfilters on `level='[Region]'` (`'"West"'`,
    `'"North"'`)
- Put it into the datasource before `<extract count` with `_edit` and `_fields`. The
  schema puts `group` after `column` and before `extract`.
- Show it on Sheet 1, the way `_on_sheet` puts a field on the sheet: add a column-instance
  of `[Core markets]` to the sheet's `<datasource-dependencies>` and a reference
  `[<_DS>].[none:Core markets:nk]` on a shelf (e.g. the `<cols />` that is still empty).
  The sheet holds only the reference, not the members.
- If `check_workbook` refuses the prepared workbook with every form tried, write one line to
  `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
_edit(folder / "demo.twbx",
      ("<extract count", _CORE_MARKETS + "<extract count"),
      (end of the sheet's datasource-dependencies, instance + end),
      ("<cols />", "<cols>[<_DS>].[none:Core markets:nk]</cols>"))
```

## DATA

`tests/LLM_TEST_PLAN.md`:

- New row in the SET table:
  `| SET-07 | Add South to the set Core markets in demo.twbx. Save. | Setup: a set Core markets with West and North, used on Sheet 1. The set keeps its internal name [Core markets] and has three members; Sheet 1 is unchanged | full | |`
- Coverage table, row "Sets": add `tableau_modify_set` to the tools and SET-07 to the
  cases.

## TESTS

- `tests/test_llm_test_run.py`:
  - `test_prepared_workbook_is_valid` runs `check_workbook` on the new setup
  - `test_setups_belong_to_cases_that_ask_for_one` checks that SET-07's Check says
    "Setup:"
  - both must pass without changes to the test file
- Slow or integration tests: none. The LLM case itself is run by hand with
  `tests/llm_test_run.py` and is not part of the commit's checks.
