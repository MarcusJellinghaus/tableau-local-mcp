# Step 1: hiding rule for embedded secrets in `datasource_info.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only. Use TDD:
> write the tests below first and watch them fail, then implement. Keep the change minimal
> (KISS). Do not touch `tools/workbook.py` or `tools/custom_sql.py`; that is step 2. Finish
> with the project's checks passing, then make exactly one commit.

## WHERE

- `src/tableau_local_mcp/datasource_info.py`
- `tests/test_datasource_info.py`
- `tests/tools/test_workbook.py` (one structure reply test, one modify reply test)
- `docs/architecture/architecture.md` (the `datasource_info.py` entry)

## WHAT

New module constants:

```python
# A secret or user key followed by "=": hides the whole value.
_SECRET_KEY = re.compile(
    r"(?<![a-z0-9])(?:password|pwd|passwd|user(?: ?name| ?id|_id)?|uid|token|secret|accountkey"
    r"|sig|apikey)\s*=",
    re.IGNORECASE,
)
# Hidden on "@" only with a ":" before it (outside a drive path); all others on any "@".
_AT_NEEDS_COLON = frozenset({"filename", "caption"})
```

Changed function (signature unchanged):

```python
def _shown_value(attr: str, value: str) -> str
```

New function:

```python
def _connection_label(named: etree._Element) -> str:
    """Return how a reply may name a <named-connection>: its caption, else its name."""
```

`_read_datasource`: `site = _shown_value("site", repo.get("site", "")) if repo is not None else ""`.

## ALGORITHM (`_shown_value`)

```
if attr in _HIDDEN_ATTRS or _SECRET_KEY.search(value): return ""                  # (a)
if "://" in value:
    if "?" in value and "@" in value: return ""                                   # (b)
    rest = value.split("?")[0].rsplit("@", 1)[-1]                                 # (c)
    return re.split(r"[/\\]", rest)[-1] if attr in _PATH_ATTRS else rest
before_at, at, _ = value.rpartition("@")
if at and (attr not in _AT_NEEDS_COLON
           or (":" in before_at and not re.match(r"[A-Za-z]:[/\\]", value))): return ""  # (d)
return _safe_path(value) if attr in _PATH_ATTRS else value                        # (e)
```

`_connection_label`: `_shown_value("caption", named.get("caption", "")) or named.get("name", "")`.

## DATA

- `_shown_value` returns `""` for a hidden value, as today; callers already treat `""` as
  "leave out" (listing) or "`<attr> changed`" (modify reply).
- `_connection_label` returns a `str`; `""` only when there is no shown caption and no name.

## Docs

- Module docstring: user names are never shown, nor a value that embeds a password, user
  name or access token (hidden when in doubt); of an absolute path only the file name.
- Update the `_shown_value` docstring to match.
- `docs/architecture/architecture.md`, `datasource_info.py` entry: "(user name hidden, as is
  any value or named-connection caption with an embedded password, user name or token; paths
  cut to the file name)".

## TESTS

`tests/test_datasource_info.py`: extend `test_shown_value` with parametrized cases. Keep the
existing ones.

The same expected value for each of `server`, `dbname` and `filename`:

| value | expected |
|---|---|
| `postgresql://user:SECRET@host/db` | `db` |
| `postgresql://user:SECRET@host` | `host` |
| `postgresql://host/db?user=u&password=SECRET` | `""` |
| `jdbc:sqlserver://host:1433;databaseName=db;password=SECRET` | `""` |
| `Server=host;Database=db;Pwd=SECRET` | `""` |
| `user:SECRET@host` | `""` |
| `https://host/f.csv?sv=1&sig=SECRET` | `""` |
| `AccountName=x;AccountKey=SECRET` | `""` |
| `postgresql://user:SEC/RET@host` | `host` |
| `postgresql://user:SE@CRET@host/db` | `db` |
| `postgresql://user:SE;CRET@host/db` | `db` |
| `postgresql://user:SE?CRET@host/db` | `""` |
| `postgresql://host/db?password=SEC/RET` | `""` |
| `Server=h;Pwd=SE;CRET` | `""` |
| `user:SEC/RET@host` | `""` |
| `PASSWORD = SECRET` | `""` |
| `User Id=me` | `""` |
| `uid =me` | `""` |
| `Server=h;client_secret=SECRET` | `""` |
| `Server=h;db_password=SECRET` | `""` |

For `caption`, `site`, `port` and `server-ds-friendly-name`:

| value | expected |
|---|---|
| `postgresql://user:SECRET@host/db` | `host/db` |
| `postgresql://user:SECRET@host` | `host` |
| `Server=host;Database=db;Pwd=SECRET` | `""` |
| `user:SECRET@host` | `""` |

Decision 4, one case each:

| attr | value | expected |
|---|---|---|
| `server` | `admin@host` | `""` |
| `dbname` | `user/SECRET@orcl` | `""` |
| `port` | `u@5432` | `""` |
| `filename` | `a:SECRET@host` | `""` |
| `filename` | `report@2024.csv` | `report@2024.csv` |
| `filename` | `Data/me@corp.com/x.csv` | `Data/me@corp.com/x.csv` |
| `filename` | `C:\Users\me@corp\x.csv` | `x.csv` |
| `caption` | `me@corp.com` | `me@corp.com` |

Plain values, shown as today:

| attr | value | expected |
|---|---|---|
| `filename` | `sales=2024.csv` | `sales=2024.csv` |
| `filename` | `a;b.csv` | `a;b.csv` |
| `dbname` | `a;b.csv` | `a;b.csv` |
| `filename` | `design=2.csv` | `design=2.csv` |
| `filename` | `guid=1.csv` | `guid=1.csv` |
| `server` | `tcp:host,1433` | `tcp:host,1433` |
| `server` | `[::1]` | `[::1]` |
| `server` | `project:region:instance` | `project:region:instance` |
| `server` | `db.example.com` | `db.example.com` |
| `dbname` | `postgresql://host/db?sslmode=require` | `db` |

`_connection_label` tests:
- `<named-connection caption='postgresql://user:SECRET@host/db' name='pg.1'/>` → `host/db`
- `<named-connection caption='Server=h;Pwd=SECRET' name='pg.1'/>` → `pg.1`
- `<named-connection name='pg.1'/>` → `pg.1`
- `<named-connection caption='Orders' name='pg.1'/>` → `Orders`

`tests/tools/test_workbook.py`: one structure reply test, `test_structure_hides_embedded_secrets`.
It uses `_workbook(...)` and a published datasource:

```xml
<datasource caption='Sales' name='federated.x'>
  <repository-location id='Sales' site='u:marker@host' />
  <connection class='sqlproxy' server='postgresql://u:marker@tableau.example.com'
    dbname='Sales' server-ds-friendly-name='Sales;pwd=marker' />
</datasource>
```

- The reply holds the line `Sales (federated.x): published datasource Sales, tableau.example.com`.
- `"marker"` is not in the reply.

`tests/tools/test_workbook.py`: one modify reply test, `test_modify_connection_reply_hides_embedded_secrets`.
It checks the change reply built by `_connection_change` (that function stays unchanged; the
new rules reach it through `_shown_value`).
- Build it like `test_modify_connection_refuses_several_named_connections`
  (`_TWB.replace("<connection class='federated' />", connection)`, `write_twb`, keep `path`),
  with `connection = "<connection class='postgres' server='postgresql://u:oldmarker@olddb' />"`.
- Run `tableau_modify_connection` with `server="postgresql://u:marker@host"`.
- Expect the reply `Modified connection of 'Sales': server 'olddb' → 'host'.` (both values
  through rule (c) and the folder cut; a value hidden by the rules would give `server changed`).
- `"marker"` is not in the reply, so neither the new nor the old secret (`oldmarker`) is.
- The saved workbook still holds the raw new value: the `server` of the connection in
  `_parse_workbook(str(path))` is `postgresql://u:marker@host`.

Slow or integration tests: none.
