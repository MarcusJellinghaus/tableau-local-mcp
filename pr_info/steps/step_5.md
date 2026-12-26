# Step 5: Calculations, parameters, groups, bins and sets

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 5
only: the new replies of the calculated field, parameter, group, bin and set tools. One commit.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`: `tableau_add_calculated_field`,
  `tableau_modify_calculated_field`, `tableau_remove_calculated_field`
- `src/tableau_local_mcp/tools/parameters.py`: `tableau_add_parameter`, `tableau_modify_parameter`,
  `tableau_remove_parameter`
- `src/tableau_local_mcp/tools/groups_bins.py`: `tableau_add_group`, `tableau_add_bin`
- `src/tableau_local_mcp/tools/sets.py`: `tableau_add_set`, `tableau_remove_set`, `tableau_modify_set`
- `src/tableau_local_mcp/set_xml.py` only if `modify_set`'s line building (`_line`) lives there
- `tests/schema_cases/reply_cases_calcs.py` (new), registered in `test_reply_snapshot.py`
- Tests asserting these replies: `tests/tools/test_calc_fields.py`, `test_parameters.py`,
  `test_groups_bins.py`, `test_sets.py`, `test_set_modify.py`, `test_table_calc_formulas.py` and
  others found by a search for the tool names

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `add_calculated_field` | `Added calculated field 'Double' ([Calculation_Double]).` | internal name, warnings (#97) |
| `modify_calculated_field` | `Changed calculated field 'X'. Old formula: SUM([Amount]).` | old formula, changed type, warnings |
| `remove_calculated_field` | `Removed calculated field 'X'.` | none (#108: see summary) |
| `add_parameter` | `Added parameter 'P' ([Parameter 2]).` | internal name, warnings |
| `modify_parameter` | `Modified parameter 'P'.` | none |
| `remove_parameter` | `Removed parameter 'P'.` | none |
| `add_group` | `Added group 'G'.` | name |
| `add_bin` | `Added bin 'Amount (bin)'.` | name (it can be generated) |
| `add_set` | `Added set 'S'.` | name |
| `remove_set` | `Removed set 'S'.` | none |
| `modify_set` | today's facts on one line: old → new values, counts, added and removed members | `No change: …` when it returns without storing |

## HOW

- Every reply goes through `_reply`.
- Warnings that the tools return today (#97) become notes, each a full sentence.
- `modify_set` builds a list of short facts and joins them into one line. It doesn't give a list
  with one fact per line.
- Probe the path where `modify_set` returns without storing. Its reply starts with `No change:`.
- `sets.py` is near the 600-line limit; the change shrinks it.

## ALGORITHM

```
modify_set:
  facts = [old → new for each changed property] + [f"added {members}", f"removed {members}", counts]
  if nothing stored: return _reply(f"No change: set '{name}' {reason}.")
  return _reply(f"Modified set '{name}': {'; '.join(fact for fact in facts if fact)}.")
```

## DATA

`str`.

## TESTS

- `tests/schema_cases/reply_cases_calcs.py`, with `ReplyCase`s for:
  - the internal name of `add_calculated_field`, with a `then` that uses `[Calculation_…]`, e.g.
    in `tableau_add_encoding`;
  - the internal name of `add_parameter`, with a `then` formula `[Parameters].[Parameter …]` in
    `tableau_add_calculated_field`;
  - the old formula and a changed type in `modify_calculated_field`;
  - a warning that stays;
  - a generated bin name, with a `then` that uses it;
  - a set name, with a `then` `tableau_modify_set` on it;
  - added and removed members of `modify_set`;
  - the `modify_set` no-change call (`No change:`).
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
