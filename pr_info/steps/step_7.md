# Step 7: Marks: encodings, tooltips, themes

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 7
only: the new replies of the encoding, colour, legend, tooltip and theme tools. One commit.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py`: `tableau_add_encoding`, `tableau_remove_encoding`,
  `tableau_set_color_palette`, `tableau_set_legend`
- `src/tableau_local_mcp/tools/tooltips.py`: `tableau_set_tooltip`
- `src/tableau_local_mcp/tools/themes.py`: `tableau_apply_theme`
- `tests/schema_cases/reply_cases_marks.py` (new), registered in `test_reply_snapshot.py`
- Tests asserting these replies: `tests/tools/test_encodings.py`, `test_tooltips.py`,
  `test_themes.py`, `test_field_refs_tooltip.py` and others found by a search for the tool names

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `add_encoding` | `Added color sum:Amount:qk on 'Sheet 1'.` / `Replaced color … on 'Sheet 1'.` | resolved field in short form `prefix:name:suffix` (the tool chose the aggregation), datasource note, `No change: …` when it returns without storing |
| `remove_encoding` | `Removed color from 'Sheet 1'.` | none |
| `set_color_palette` | `Set colors on 'S'.` / `Set colors on 'S', new palette 'S Region'.` | name of a palette the tool created |
| `set_legend` | `Set legend on 'Sheet 1'.` | `No change: …` when it returns without storing |
| `set_tooltip` | `Added tooltip on 'Sheet 1'.` / `Replaced tooltip on 'Sheet 1'.` | added or replaced |
| `apply_theme` | `Applied theme to 3 worksheets. Sheets without a color encoding: A, B.` | count, skipped sheets |

## HOW

- The short form is the column-instance name without brackets and datasource, e.g.
  `[federated.sales].[sum:Amount:qk]` → `sum:Amount:qk`. Use `formula_text._split_chain` and
  `_unbracket`. Don't write new parsing.
- "Replaced": probe how `add_encoding` tells an existing encoding of the same type today. Use that
  state for the verb.
- The datasource note: `_datasource_note(root, params.datasource_name, ds)` from `worksheet_xml.py`.
- Probe both no-change paths (`add_encoding`, `set_legend`). Each replies `No change: <reason>.`.
- Count with `_count(n, "worksheet")`.

## ALGORITHM

```
add_encoding:
  if nothing stored: return _reply(f"No change: {reason}.")
  verb = "Replaced" if an encoding of this type existed else "Added"
  return _reply(f"{verb} {enc_type} {short} on '{sheet}'.", _datasource_note(root, given, ds))
```

## DATA

`str`.

## TESTS

- `tests/schema_cases/reply_cases_marks.py`, with `ReplyCase`s for:
  - "Added" and "Replaced" of `add_encoding`;
  - the short field, with a `then` that uses it, e.g. `tableau_add_sort` or
    `tableau_add_worksheet_filter` with `sum:Amount:qk`;
  - the datasource note with two datasources;
  - the `add_encoding` and `set_legend` no-change calls;
  - the new palette name of `set_color_palette`. Add a `then` only if a tool accepts a palette
    name;
  - "Replaced tooltip";
  - the skipped sheets of `apply_theme`.
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
