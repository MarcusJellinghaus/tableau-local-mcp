# Summary: #110 — renaming a datasource updates all its references

## Problem

`tableau_set_datasource_caption` (`src/tableau_local_mcp/tools/workbook.py`) searches
`.//datasource`, which also matches the `<datasource>` references inside sheets,
dashboards and actions. It changes the first match and stops:

- the datasource is renamed, its references keep the old caption;
- a second rename by the old name finds a stale reference and renames only that;
- empty, space-only, `Parameters` and already-taken captions are accepted.

## Design changes

| Before | After |
|---|---|
| Own lookup over `.//datasource`, first match wins | Shared `_find_datasource` (top-level datasources only, ignores case, refuses an ambiguous caption, lists the available ones). Unchanged helper |
| Only one element gets the caption | One loop over `.//datasources/datasource`. Every element whose internal `name` equals the datasource's gets the new caption: the datasource itself and all its references (sheet `<view>`, `<dashboard>`, `<actions>`, `<shared-view>`). References without a caption get one too |
| No input checks | Checks before the first change: stripped `new_caption` not empty; not `Parameters` (any case); not the caption or internal name (any case) of another top-level datasource |
| Each failure returns its own text | Every refusal raises `ValueError`. One `except ValueError as e: return f"Error: {e}"` turns them into the reply. #88 later only swaps the exception type |
| Multi-line Markdown reply | One line: old name, new name, number of references (`count - 1`, the datasource itself left out) |

Kept as they are, on purpose:

- References are matched by internal `name`, not by caption: two datasources can have
  the same caption.
- `.//datasources/datasource`, not `.//datasource`: story points hold `<datasource>`
  elements where the schema forbids `caption`. `<named-connection>` is a different tag
  and keeps its caption.
- No `min_length` and no `str_strip_whitespace` on the input model: the stripping
  happens in the tool, so `tests/tool_snapshot.json` stays unchanged (tool descriptions
  aren't part of the snapshot).
- Renaming to the datasource's own current name is allowed and rewrites the references:
  this repairs workbooks the bug left with old captions. The datasource itself is left
  out of the "already taken" check, so "demo" → "Demo" works.
- No new helper functions, no new modules.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/workbook.py` | Rewrite `tableau_set_datasource_caption`. Update its tool description |
| `tests/tools/test_workbook.py` | New tests for the rename. Module docstring covers all tools of `tools/workbook.py` |
| `tests/schema_cases/cases_datasource.py` | Case `set_datasource_caption-sales`: its XPath checks that the datasource and every reference have the new caption |
| `README.md` | One line: the tool also updates the references |

No files are created or deleted outside `pr_info/`.

## Not a step

LLM test case CONN-02 (`tests/LLM_TEST_PLAN.md`) already describes the expected result
and isn't waiting for any issue. It needs no file change. It starts a paid Claude
session, so the user runs it after the merge:
`.venv/Scripts/python tests/llm_test_run.py CONN-02`.

## Steps

1. [step_1.md](./step_1.md): fix the rename, with tests, the schema case and docs (one commit).
