# Step 8: Format and annotations

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 8
only: the new replies of the formatting, reference line, annotation and totals tools. One commit.

## WHERE

- `src/tableau_local_mcp/tools/formatting.py`: `tableau_format_field`, `tableau_set_axis`,
  `tableau_set_worksheet_format`
- `src/tableau_local_mcp/tools/annotations.py`: `tableau_add_reference_line`,
  `tableau_remove_reference_line`, `tableau_add_annotation`, `tableau_remove_annotation`,
  `tableau_add_totals`
- `tests/schema_cases/reply_cases_format.py` (new), registered in `test_reply_snapshot.py`
- Tests asserting these replies: `tests/tools/test_formatting.py`, `test_annotations.py` and others
  found by a search for the tool names

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `format_field` | `Set format of 'Amount'.` | none |
| `set_axis` | `Set axis of 'Amount' on 'Sheet 1'.` | none |
| `set_worksheet_format` | `Set format of 'Sheet 1'.` | none |
| `add_reference_line` | `Added refline0 on 'Sheet 1'.` | id |
| `remove_reference_line` | `Removed 2 reference lines from 'Sheet 1'.` | count |
| `add_annotation` | `Added annotation on 'Sheet 1'.` | none |
| `remove_annotation` | `Removed 1 annotation from 'Sheet 1'.` | count |
| `add_totals` | `Grand totals on 'Sheet 1': rows on, columns off.` | both states (an omitted flag clears a total); `No change: …` when it returns without storing |

## HOW

- `add_totals` today says "Successfully added Grand Totals" even when it only removed them. The
  new text names the resulting state of both totals, read from the flags it applied.
- Probe the `add_totals` no-change path.
- Counts through `_count(n, "reference line")` and `_count(n, "annotation")`.

## ALGORITHM

```
add_totals:
  if nothing stored: return _reply(f"No change: {reason}.")
  state = lambda on: "on" if on else "off"
  return _reply(f"Grand totals on '{sheet}': rows {state(rows)}, columns {state(cols)}.")
```

## DATA

`str`.

## TESTS

- `tests/schema_cases/reply_cases_format.py`, with `ReplyCase`s for:
  - the id of `add_reference_line`, with a `then` `tableau_remove_reference_line` using it;
  - the counts of both remove tools;
  - both states of `add_totals`, including a call that only removes totals ("rows off, columns
    off");
  - the `add_totals` no-change call.
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
