# Step 3: Optional parameters without `null`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) for
issue #105. Steps 1 and 2 are done. Write the tests first, then the code, then regenerate and
review the snapshot. One commit.

## WHERE

- `src/tableau_local_mcp/app.py` (`_compact_schema`)
- `src/tableau_local_mcp/tools/annotations.py`, `filters_datasource.py`, `filters_worksheet.py`,
  `sorts.py`, `formatting.py`, `themes.py` (parameter texts only)
- `tests/test_mcp_client.py`
- `tests/tool_snapshot.json` (regenerated)
- `docs/architecture/architecture.md`

## WHAT

`_compact_schema` gets two more rules; the signature stays.

## HOW

Add to the dict branch of `_compact_schema`:

- `"default"` with value `None` → drop. Other defaults (62 parameters) stay.
- After building the dict: if it has `anyOf`, remove `{"type": "null"}` from it. If one
  alternative is left, drop `anyOf` and merge that alternative into the dict
  (`{**alternative, **rest}`); if several are left, keep them in `anyOf`.

The rule applies wherever it matches. No model has a required nullable parameter or nullable
list items, so only optional parameters are affected. `schema_name` of
`tableau_describe_hyper_table` loses `null` and keeps its default `"Extract"`.

## ALGORITHM

```
out = {...}  # as in step 2, plus: skip key "default" when value is None
if "anyOf" in out:
    rest = [alt for alt in out["anyOf"] if alt != {"type": "null"}]
    if len(rest) == 1: del out["anyOf"]; out = {**rest[0], **out}
    else: out["anyOf"] = rest
return out
```

## DATA

`{"anyOf": [{"type": "string"}, {"type": "null"}], "default": null, "description": "…"}` →
`{"type": "string", "description": "…"}`.

## Parameter texts

The schema no longer offers `null`, so these say "If omitted, …":

| File | Parameter | New text |
|---|---|---|
| `annotations.py` | `refline_id` | "Reference line ID to remove (e.g., 'refline0'). If omitted, removes all." |
| `annotations.py` | `text_match` | "Text to match for removal. If omitted, removes all." |
| `filters_datasource.py` | `field_name` | "Field name to remove filter for. If omitted, removes all." |
| `filters_worksheet.py` | `field_name` | "Field name of filter to remove. If omitted, removes all filters." |
| `sorts.py` | `field_name` | "Field name to remove sort from. If omitted, removes all sorts." |
| `formatting.py` (`SetAxisInput`) | `field_name` | last sentence → "If omitted, formats apply to all axes." |
| `themes.py` | `worksheet_names` | "Worksheets to style. If omitted, applies to ALL worksheets." |
| `themes.py` | `dashboard_name` | "Dashboard whose background should be set. If omitted, skipped." |

## TESTS

`tests/test_mcp_client.py`, written first:

- `test_listed_schemas_offer_no_null` (fails before): with `hyper.enable_query_tool()`, for every
  listed tool `json.dumps(tool.inputSchema, separators=(",", ":"))` contains neither
  `{"type":"null"}` nor `"default":null`.
- `test_explicit_null_still_works`: `_call("tableau_list_fields", {"filepath": str(twb_path),
  "datasource_name": None})` is not an error and holds "Amount".

Snapshot: regenerate `tests/tool_snapshot.json` with `UPDATE_TOOL_SNAPSHOT=1` (via `env_vars`)
on `tests/test_tool_snapshot.py`, then rerun without it. Review the diff with
`mcp__mcp-workspace__git` (`diff`):

- Expected: about 53 tools, about 1,400 lines removed and 200 added. Only `null` alternatives
  and `null` defaults go, and single alternatives move up into the property.
- If the diff changes anything else (a non-null default, a constraint, a parameter name,
  annotations), write one line to `pr_info/.blocked.txt` and stop.

Existing tests that pass `None` explicitly (`tests/tools/test_actions.py`,
`tests/tools/test_filters_worksheet.py`) call the tools directly and keep passing.

Slow or integration tests: none beyond the in-memory client sessions in this file.

## Docs

`docs/architecture/architecture.md`, section "Tool list sent to clients": optional parameters
are listed without the `null` alternative and the `null` default. Leaving a parameter out
always works. An explicit `null` works on the server only where it works today
(`tableau_create_worksheet` still refuses it for `datasource_name`, `color`, `size`, `label`
and `title`), and a client that checks arguments against the listed schema refuses it.
