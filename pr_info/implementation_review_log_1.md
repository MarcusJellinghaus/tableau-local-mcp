# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/datasource_info.py:20` — medium — Because of the `(?<![a-z0-9])` lookbehind in `_SECRET_KEY`, a key name glued to another word is not matched. `ClientSecret=`, `AccessToken=`, `SessionToken=`, `ProxyPassword=` and `DbUser=` in a `server`, `dbname`, caption or friendly name are shown in full, which goes against the issue's "when in doubt, hide" goal. Only keys after `_` or a non-letter (`client_secret=`, `db_password=`) are hidden. Fix: keep the lookbehind only for the short keys that cause false positives (`sig`, `uid`, `user…`). Let `password|passwd|pwd|token|secret|apikey|accountkey` match at the end of any key, and add a test case such as `Server=h;ClientSecret=SECRET` → `""`.
`src/tableau_local_mcp/tools/workbook.py:381` — low — The docstring of `_connection_change` still says only the user name and a path that cuts to nothing are just named. With this change, a value with an embedded secret also gives `<attr> changed`.

**Decisions**:

tasks

- In src/tableau_local_mcp/datasource_info.py:20, change the `_SECRET_KEY` pattern so the `(?<![a-z0-9])` lookbehind applies only to the short keys that cause false positives (`sig`, `uid`, `user…`). Let `password|passwd|pwd|token|secret|apikey|accountkey` match at the end of any key name, so `ClientSecret=`, `AccessToken=`, `SessionToken=` and `ProxyPassword=` are hidden. Add test cases such as `Server=h;ClientSecret=SECRET` → `""` and `AccessToken=...`, and keep the existing false-positive tests passing.
- Update the docstring of `_connection_change` in src/tableau_local_mcp/tools/workbook.py (around line 381) to say that a value with an embedded secret also gives only `<attr> changed`, alongside the user name and a path that cuts to nothing.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
