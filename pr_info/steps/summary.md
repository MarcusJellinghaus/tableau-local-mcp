# Summary: hide passwords, user names and tokens embedded in connection values (#187)

## Problem

`_shown_value` in `src/tableau_local_mcp/datasource_info.py` hides only the `username`
attribute. A login or token stored inside `server`, `dbname`, `filename`, `port`,
`server-ds-friendly-name`, the `<repository-location site>` or a `<named-connection caption>`
reaches the reply: `postgresql://user:SECRET@host` is shown as `user:SECRET@host`.

## Goal

No reply shows a password, user name or access token embedded in a connection value or a
named connection's caption. When in doubt, the value is hidden (`""`). A hidden caption is
replaced by the connection's `name`. Only the reply text changes: `tableau_modify_connection`
still writes the raw value. Datasource captions are out of scope.

## Architectural / design changes

- **`datasource_info.py` is still the only place that decides what a reply may show.**
  `_shown_value(attr, value)` gets rules (a) to (e), applied in order to the complete raw value
  before the folder cut of `_safe_path`:
  - (a) a secret or user key (`_SECRET_KEY`, case-insensitive, optional spaces before `=`)
    followed by `=` anywhere → hidden
  - (b) a URL (`://`) with both `?` and `@` → hidden
  - (c) any other URL → drop the query and everything up to the last `@`. A path attribute
    (`server`, `dbname`, `filename`) then keeps only its last path part; every other attribute
    keeps host and path.
  - (d) not a URL, with an `@`:
    - `filename` and `caption` (the new set `_AT_NEEDS_COLON`) are hidden only when a `:`
      comes before the last `@` and the value is not a drive path (`C:\` or `C:/`)
    - every other attribute is hidden on any `@`
  - (e) otherwise as today: `_safe_path` for the path attributes, the value unchanged otherwise
- **There is no connection-string parser.** The rules are string checks plus one regex.
  `_ABSOLUTE` and `_safe_path` stay as they are.
- **New helper `_connection_label(named_connection)`** in `datasource_info.py`. It returns
  the caption as `_shown_value("caption", …)` shows it, else the connection's `name`. The two
  tool modules that show named-connection captions call it instead of reading `caption`
  themselves.
- **`site` now passes through `_shown_value`** in `_read_datasource`. `port` and
  `server-ds-friendly-name` already go through `_shown_attr` and get the new rules with no
  change.
- **`_connection_change` in `tools/workbook.py` stays as it is.** It already passes the old
  and the new value through `_shown_value`. A hidden value gives `<attr> changed`.
- **No tool docstring changes**, so `tests/description_snapshot.json` stays the same.

Known limit, accepted by the issue (decision 4): `user/SECRET@orcl` in `filename` or a caption
is still shown.

## Files

Modified:

| File | Change |
|---|---|
| `src/tableau_local_mcp/datasource_info.py` | `_SECRET_KEY`, `_AT_NEEDS_COLON`, rules in `_shown_value`, `_connection_label`, `site` through `_shown_value`, module docstring |
| `src/tableau_local_mcp/tools/workbook.py` | `_target_connection` labels via `_connection_label` |
| `src/tableau_local_mcp/tools/custom_sql.py` | `_datasource_section` labels via `_connection_label` |
| `tests/test_datasource_info.py` | `test_shown_value` cases, `_connection_label` tests |
| `tests/tools/test_workbook.py` | structure reply test, modify reply test, modify refusal reply test |
| `tests/tools/test_custom_sql.py` | label reply test |
| `docs/architecture/architecture.md` | `datasource_info.py` entry |

Created: none (apart from these plan files).

## Steps

1. [step_1.md](./step_1.md): the rule in `datasource_info.py`, `_connection_label`, `site`
   through `_shown_value`, docs, unit tests, and the structure and modify reply tests
2. [step_2.md](./step_2.md): the named-connection labels in `tools/workbook.py` and
   `tools/custom_sql.py`, with their reply tests
