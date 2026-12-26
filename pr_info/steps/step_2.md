# Step 2 — `_read_datasource` and the compact `tableau_read_workbook_structure` reply

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only. Step 1
> is done: `datasource_info.py` has `_safe_path`, `_shown_value` and `_real_connections`. Write the tests
> first, see them fail, then the code. Keep it minimal; one commit with tests, code and
> passing checks.

## Precondition

The sample test expects the reply in `summary.md` exactly. Before writing code, check with
a scratch probe that `demo.twb` inside `tests/sample_workbooks/basic/demo.twbx` has
`source-build` starting with `2026.3.3 `, `version='18.1'`, one named connection of class
`textscan` with `filename` ending in `demo.csv`, and an `<extract>`. If any of this doesn't
hold, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Change: `src/tableau_local_mcp/datasource_info.py` — add the data classes and
  `_read_datasource`
- Change: `src/tableau_local_mcp/tools/workbook.py` — rewrite
  `tableau_read_workbook_structure` and its docstring; add formatting helpers
- Change: `docs/architecture/architecture.md` — extend the `datasource_info.py` line from
  step 1 with ``; extract state; number of calculated fields``
- Change: `tests/test_datasource_info.py`, `tests/tools/test_workbook.py`
- Change, only if needed: `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`

## WHAT

```python
# datasource_info.py
@dataclass(frozen=True)
class ConnectionInfo:
    """Allow-listed attributes of one real connection, as _shown_value lets a reply show them."""
    cls: str
    filename: str = ""
    server: str = ""
    port: str = ""
    dbname: str = ""
    friendly_name: str = ""   # server-ds-friendly-name
    site: str = ""            # <repository-location site> of the datasource

    @property
    def kind(self) -> str: ...   # "published" | "file" | "database" | "other"

@dataclass(frozen=True)
class DatasourceInfo:
    name: str
    caption: str
    connections: tuple[ConnectionInfo, ...]
    extract: bool | None        # None: no <extract>; False: switched off
    calculated_fields: int

def _read_datasource(ds: etree._Element) -> DatasourceInfo: ...
```

```python
# tools/workbook.py
def _connection_text(conn: ConnectionInfo) -> str: ...
def _datasource_lines(info: DatasourceInfo) -> list[str]: ...
def _section(title: str, items: list[str]) -> list[str]: ...   # [f"{title} ({n}):", *items]
```

## HOW

- `tools/workbook.py` imports `ConnectionInfo`, `DatasourceInfo`, `_read_datasource` from
  `tableau_local_mcp.datasource_info`; `os` is no longer needed there if nothing else uses it.
- Keep the docstring's first line. Replace the free text with what the reply holds, for
  example: "Shows the Tableau release that saved the file, then the datasources,
  worksheets, dashboards (stories included) and parameters, one per line. A datasource line
  holds its caption and internal name, where the data comes from (file, database or
  published datasource; several connections get a line each), its extract and the number
  of calculated fields. User names, passwords and the folders of absolute paths are never
  shown." Clients don't see `Returns:` (#105); update it to match anyway.
- Run `test_tool_list_size_budget`; raise `TOOL_LIST_LIMIT` only if it fails.

## ALGORITHM

```
kind:  "published" if cls == "sqlproxy" else "file" if filename
       else "database" if server or dbname else "other"

_read_datasource(ds):
    repo = ds.find("repository-location"); site = repo.get("site", "") if repo is not None else ""
    per c in _real_connections(ds), with shown(a) = _shown_value(a, c.get(a, "")):
        ConnectionInfo(shown("class"), shown("filename"), shown("server"), shown("port"),
                       shown("dbname"), shown("server-ds-friendly-name"), site)
    # no attribute list here: _shown_value holds the only path-attribute list
    ext = ds.find("extract"); extract = None if ext is None
          else ext.get("enabled", "true").lower() not in ("false", "0")
    calcs = direct <column> children with a <calculation> child or a calculation attribute

_connection_text(c):
    published → ", ".join non-empty of "published datasource", friendly_name or dbname,
                server, f"site {site}"
    file      → f"{cls} {filename}"
    database  → " ".join non-empty of cls, f"{server}:{port}" if server and port else server, dbname
    other     → cls

_datasource_lines(d):
    label = f"{caption} ({name})" if caption and caption != name else name
    texts = [_connection_text(c) for c in d.connections]
    parts = texts if len(texts) == 1 else []
    if d.extract is False: parts += ["extract switched off"]
    elif d.extract: parts += ["with extract" if texts else "extract only"]
    elif not texts: parts += ["no connection"]
    if n := d.calculated_fields: parts += [f"{n} calculated field" + ("s" if n > 1 else "")]
    return [f"{label}: {', '.join(parts)}".rstrip()] + (["  " + t for t in texts] if len(texts) > 1 else [])

tableau_read_workbook_structure:
    build = (root.get("source-build") or "").partition(" ")[0]; fmt = root.get("version") or "unknown"
    first = f"Saved by Tableau {build} (file format {fmt})" if build else f"File format {fmt}"
    datasources = ./datasources/datasource without name "Parameters"  → always listed
    worksheets  = names of ./worksheets/worksheet                       → always listed
    dashboards  = names of ./dashboards/dashboard (stories too, no mark) → only if any
    parameters  = f"{caption or name} ({datatype})" for direct <column> of Parameters → only if any
    return "\n".join(lines)          # no headings, no file name, no trailing newline
```

Errors keep the existing `Error reading workbook: …` text.

## DATA

- `_read_datasource` → `DatasourceInfo` as above; values never empty-checked by callers
  beyond "skip empty".
- Reply: plain lines; `Datasources (N):`, `Worksheets (N):`, `Dashboards (N):`,
  `Parameters (N):` sections in that order.

## TESTS

`tests/test_datasource_info.py`:

- `_read_datasource` on a federated datasource with one textscan connection, an
  `<extract enabled='0'>` and two calculated fields (one a bin) → expected
  `DatasourceInfo`, with `extract is False` and `calculated_fields == 2`.
- `kind` for `sqlproxy`, a file, a database and a class-only connection.

`tests/tools/test_workbook.py`:

- Replace `test_worksheet_datasource_references_are_not_counted` and
  `test_calculated_fields_are_counted_except_for_parameters` with one test asserting the
  full reply for `_TWB`:

  ```
  File format 18.1
  Datasources (1):
  Sales (federated.sales): no connection, 2 calculated fields
  Worksheets (1):
  Sheet 1
  Parameters (1):
  Top N (integer)
  ```

- Sample: copy `tests/sample_workbooks/basic/demo.twbx` to `tmp_path` and assert the reply
  equals the 164-character text in `summary.md`.
- Datasource variants, parametrised (datasource XML → expected datasource line(s)):
  - one database (federated, `postgres`, server, port, dbname) →
    `postgres db.example.com:5432 sales`
  - a join over two sources → the line ends with `:`, and each source gets a line
    indented by two spaces
  - a direct connection (`excel-direct filename='Data/b.xlsx'`) → `excel-direct Data/b.xlsx`
  - no connection → `no connection`
  - a published datasource (`sqlproxy`, `server-ds-friendly-name='Sales'`,
    `<repository-location site='Marketing'>`) →
    `published datasource Sales, tableau.example.com, site Marketing`
  - extract only → `extract only`
  - extract switched off (`enabled='0'`) → `textscan a.csv, extract switched off`
  - an absolute path in the database name (`hyper`, `dbname='C:\Users\marker\x.hyper'`)
    → `hyper x.hyper`
- One workbook with two datasources (one with two connections, an extract and two
  calculated fields, one of them a bin), two worksheets, a dashboard, a story
  (`<dashboard type='storyboard'>` whose `<story-point>` holds `<capturedDeltas>` with a
  nested `<worksheet>` and `<dashboard>`, the form the schema allows) and two parameters →
  assert the full reply. The nested sheets aren't counted, and the story is listed under
  Dashboards without a mark.
- Marker: a datasource with `_SECRET_CONNECTION` from step 1 → `marker` doesn't appear in
  the reply; the line shows `textscan a.csv`.

Slow or integration tests exercising this step: none (the project registers no markers).
