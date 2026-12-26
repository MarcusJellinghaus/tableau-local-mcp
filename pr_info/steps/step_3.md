# Step 3 — `tableau_create_dashboard`: title with `show_title=False` is written and noted

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Write the tests first, see them fail, then implement. One commit: tests + implementation, all
project checks passing.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` — `tableau_create_dashboard`
- `tests/tools/test_titles_and_texts.py` — add tests

## WHAT

No new function. `if params.title and params.show_title:` becomes `if params.title:` before
`_set_layout_title(dash, params.title)`. The reply gets a note line before `{notes}`.
`dashboards.py` must stay ≤ 600 lines (see step 1 for the `_new_uuid` fallback).

## ALGORITHM

```
if params.title: _set_layout_title(dash, params.title)
...
title_note = "Title saved, but not shown (show_title=false).\n\n" if params.title and not params.show_title else ""
reply = ... f"{title_note}{notes}**Important:** ..."
```

## DATA

The reply is a success (`✅ Created dashboard ...`) with the extra line
`Title saved, but not shown (show_title=false).` It is a note, not an error.

## TESTS

Add to `tests/tools/test_titles_and_texts.py`:

- `title="T"`, `show_title=False`: `layout-options/title//run` text is `["T"]`, no title zone,
  the reply has the note.
- `title="T"`, `show_title=True`: title written as today, no note.
- `title` omitted or `""` with `show_title=False`: no note, no `layout-options`.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py`.
