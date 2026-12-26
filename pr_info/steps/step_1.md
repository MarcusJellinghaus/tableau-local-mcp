# Step 1 — Core module `datasource_info.py`; safe `tableau_modify_connection` reply

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only.
> Write the tests first, see them fail, then the code. Keep it minimal; one commit with
> tests, code and passing checks. Don't touch `tableau_read_workbook_structure` (step 2).

## WHERE

- New: `src/tableau_local_mcp/datasource_info.py`
- New: `tests/test_datasource_info.py`
- Change: `src/tableau_local_mcp/tools/workbook.py` (`_target_connection`,
  `tableau_modify_connection` and its docstring)
- Change: `.importlinter` — add `datasource_info` to the bottom layer:
  `app | state | xml_helpers | models_common | twb_writer | datasource_info`
- Change: `docs/architecture/architecture.md`
  - in the core module list: ``- `datasource_info.py`: what a datasource reads from: its
    real connections, and which connection values a reply may show (user name hidden,
    paths cut to the file name)``
  - under Rules: ``- Connection attributes reach a reply only through the allow list of
    `datasource_info.py`; user names, passwords, tokens and connect strings never do.``
- Change: `tests/tools/test_workbook.py`, `tests/test_mcp_client.py`

## WHAT

```python
# datasource_info.py
"""Read what a datasource gets its data from, without secrets or user folders."""

_ABSOLUTE = re.compile(r"[A-Za-z]:|[/\\]")
_PATH_ATTRS = frozenset({"server", "dbname", "filename"})   # the only path-attribute list
_HIDDEN_ATTRS = frozenset({"username"})

def _safe_path(value: str) -> str: ...
def _shown_value(attr: str, value: str) -> str: ...   # "" = show nothing
def _real_connections(ds: etree._Element) -> list[etree._Element]: ...
```

## HOW

- `tools/workbook.py` imports `_real_connections` and `_shown_value` from
  `tableau_local_mcp.datasource_info`. It holds no list of path or hidden attributes:
  which connection values a reply may show is decided only in `datasource_info.py`.
- `_target_connection(ds)` keeps its signature, errors and message texts:

  ```
  conn = ds.find("connection");  None → ValueError("No connection element …")
  real = _real_connections(ds)
  len(real) > 1 → ValueError listing r.getparent() caption or name, as today
  return real[0] if real else conn        # bare federated: edit the wrapper, as today
  ```

- Docstring of `tableau_modify_connection`, free text: add one sentence, e.g. "The reply
  names each changed attribute; the user name is never shown, and of an absolute path only
  the file name." Its free text counts towards `TOOL_LIST_LIMIT` in
  `tests/test_mcp_client.py`; raise the limit in this commit only if the test fails.

## ALGORITHM

```
_safe_path(value):
    if _ABSOLUTE.match(value) or "://" in value:
        return re.split(r"[/\\]", value)[-1]      # trailing slash → "" (skipped by callers)
    return value

_real_connections(ds):
    conn = ds.find("connection")                   # direct child: never the extract's
    if conn is None: return []
    if conn.get("class") != "federated": return [conn]
    return conn.findall("named-connections/named-connection/connection")

_shown_value(attr, value):                         # what a reply may show of one value
    if attr in _HIDDEN_ATTRS: return ""
    return _safe_path(value) if attr in _PATH_ATTRS else value

tableau_modify_connection, per given attribute:
    old, new = ("(not set)" if not v else _shown_value(attr, v)   # missing or ''
                for v in (conn.get(attr), value))
    line = f"- {attr}: `{old}` → `{new}`" if old and new else f"- {attr} changed"
    # "changed" only for the user name and a path that cuts to nothing
```

## DATA

- `_safe_path` → `str`, possibly `""`.
- `_shown_value` → `str`; `""` for a hidden attribute or a path that cuts to nothing.
- `_real_connections` → list of `<connection>` elements, possibly empty.
- Modify reply: unchanged frame (`Modified connection for datasource '…':`, the lines, the
  save reminder); only the change lines differ.

## TESTS

`tests/test_datasource_info.py` (new):

- `_safe_path`, parametrised:
  `demo.csv` → `demo.csv`; `Data/Extracts/demo.hyper` → unchanged;
  `C:\Users\marker\demo.csv` → `demo.csv`; `/home/marker/demo.csv` → `demo.csv`;
  `\\server\marker\demo.csv` → `demo.csv`; `file://host/marker/demo.csv` → `demo.csv`;
  `C:\Users\marker\` → `""`; `db.example.com` → unchanged.
- `_shown_value`, parametrised: `username` → `""` for any value; `filename`, `dbname` and
  `server` with an absolute path → the file name; `port` `5432` → unchanged;
  `filename` with a relative path → unchanged.
- `_real_connections`: federated with two named connections → both inner connections in
  order; direct `sqlproxy` connection → `[it]`; no `<connection>` → `[]`; bare federated →
  `[]`; a datasource with only `<extract><connection class='hyper'/></extract>` → `[]`.

`tests/tools/test_workbook.py`:

- Add a module constant `_SECRET_CONNECTION`: a federated `<connection>` with one named
  connection whose inner `<connection class='textscan'>` holds the text `marker` in
  `username`, `password`, `token`, `oauth-config-id`, `odbc-connect-string-extras`,
  `one-time-sql`, `directory`, `schema`, `warehouse`, and `filename='C:\Users\marker\a.csv'`.
  Step 2 reuses it.
- New: modify on that datasource with `username="marker2"` and
  `filename="D:\marker2\b.csv"` → reply has `- username changed` and
  ``- filename: `a.csv` → `b.csv` ``, and no `marker` anywhere.
- New: old `filename` ending in `\` → `- filename changed`.
- New: old `port=''`, new `5432` → ``- port: `(not set)` → `5432` ``.
- `test_modify_connection_refuses_several_named_connections` stays unchanged and passes.

`tests/test_mcp_client.py`:

- `test_log_file_holds_no_tool_parameters`: replace `assert "marker_user" in _text(modified)`
  with `assert "username changed" in _text(modified)`; the log check stays.

Slow or integration tests exercising this step: none (the project registers no markers).
