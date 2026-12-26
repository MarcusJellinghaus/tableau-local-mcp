# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

src/tableau_local_mcp/formula_fields.py:245 — medium — In a datasource with no physical fields (e.g. a published one), a bare `[Rate]` that names only a parameter is written unchanged and only gets the "not checked" warning. The issue requires this to be an error that suggests `[Parameters].[Rate]`. Check for a parameter hit before returning None, and add a test case next to `test_datasource_without_physical_fields_keeps_unknown_references`.
docs/architecture/architecture.md:66 — low — The `formula_fields.py` entry covers only the lookup and resolve part. It leaves out `_shown_formula`, `_unique_internal_name`, `_check_new_field_name`, `_prepare_new_field` and `_sanitize_field_name` (moved here from `tools/calc_fields.py`). The other entries in this doc list their modules' helpers, and #100, #106, #108 and #116 will reuse these.

**Decisions**:

tasks

- In src/tableau_local_mcp/formula_fields.py (~line 245), when the datasource has no physical fields, check whether a bare reference like `[Rate]` matches a parameter before returning None; if it does, raise/report an error that suggests `[Parameters].[Rate]` instead of writing it unchanged with only the 'not checked' warning. Add a test next to `test_datasource_without_physical_fields_keeps_unknown_references` covering a bare parameter name in a datasource without physical fields.
- In docs/architecture/architecture.md (~line 66), extend the `formula_fields.py` entry to also list the helpers moved from `tools/calc_fields.py`: `_shown_formula`, `_unique_internal_name`, `_check_new_field_name`, `_prepare_new_field` and `_sanitize_field_name`, each with a short description matching the style of the other entries.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

src/tableau_local_mcp/formula_fields.py:324 — low — `_shown_ref` rebuilds the whole field list (`_known_fields`, which walks every column of the datasource and creates a new element for each raw column) several times per reference: once in `_stored_field` and again in `_resolve_ref` / `_match`, plus more on a miss. `tableau_list_calculated_fields` (`tools/calc_fields.py:69`) does this for every reference of every calculated field, so on large workbooks the list tool's cost grows with calcs × references × columns. I worked this out from the code and did not measure it. Fix: build `_known_fields(ds)` once per call and pass it down.

**Decisions**:

dismiss

**Changes**:

dismiss
