# Step 1: Engine reads any extract of a .twbx

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`. Write the tests
> first, then the code, and make all checks pass. Produce one commit. Do not change the tools
> in `tools/hyper.py` in this step.

## WHERE

- `src/tableau_local_mcp/state.py`
- `src/tableau_local_mcp/hyper_engine.py`
- `docs/architecture/architecture.md`
- `tests/conftest.py`
- `tests/test_hyper_engine.py`

## WHAT

`state.py`:

```python
# .twbx -> (its stamp when unpacked, its extract folder, {.hyper entry name: unpacked path})
hyper_extracts: dict[str, tuple[FileStamp, str, dict[str, str]]] = field(default_factory=dict)
```

`hyper_engine.py`:

```python
def _extract_names(filepath: str) -> list[str]: ...
def _datasource_labels(filepath: str) -> dict[str, list[str]]: ...
def _extract_label(entry: str, labels: dict[str, list[str]]) -> str: ...
def _resolve_hyper_path(filepath: str, extract_name: str | None = None) -> str: ...
def _unpack(filepath: str, stamp: FileStamp, entry: str) -> str: ...
```

## HOW

- `hyper_engine.py` imports `_parse_workbook` from `workbook_io` and `etree` from `lxml`, and
  `shutil`, which it already imports. Both imports follow the layer contract.
- `_extract_names` checks the path (`_check_path`), raises `FileNotFoundError` with today's
  "File not found" message when `_file_stamp` is `None`, and returns `[]` for a `.hyper` file.
  For a `.twbx` it returns the names that end in `.hyper` in zip order. If there are none it
  raises the `ValueError` that `_resolve_hyper_path` raises today ("No .hyper extract found …").
- `_datasource_labels` calls `_parse_workbook(filepath)` and catches only
  `(ValueError, etree.XMLSyntaxError)`, returning `{}` in that case.
- The new error messages must not contain "does not exist" or "syntax error":
  `tableau_query_hyper` turns those phrases into SQL hints.

## ALGORITHM

`_resolve_hyper_path(filepath, extract_name)`:

```
names = _extract_names(filepath); path = _check_path(filepath)
if not names: (a .hyper file) if extract_name is not None: raise ValueError(f"extract_name applies only to a .twbx; '{base}' is a .hyper file"); else return path
if extract_name is None and len(names) > 1: raise ValueError(f"'{base}' holds {n} extracts; set extract_name to one of: " + labels of all names)
if extract_name is not None and extract_name not in names: raise ValueError(f"No extract named '{extract_name}' in '{base}'. Available: " + labels of all names)
return _unpack(path, _file_stamp(path), extract_name or names[0])
```

`_unpack(filepath, stamp, entry)`:

```
cached = context.hyper_extracts.get(filepath)
if cached is None or cached[0] != stamp or not os.path.isdir(cached[1]):
    if cached: shutil.rmtree(cached[1], ignore_errors=True)
    cached = (stamp, tempfile.mkdtemp(dir=_server_temp_dir()), {}); store it in the cache
if the entry is not in cached[2], or its file is gone: cached[2][entry] = ZipFile(filepath).extract(entry, tempfile.mkdtemp(dir=cached[1]))
return cached[2][entry]
```

`_datasource_labels`: for each `root.findall("./datasources/datasource")`, take
`caption = ds.get("caption") or ds.get("name", "")`. Take the set of
`c.get("dbname", "").replace("\\", "/")` over `ds.iter("connection")`, skipping empty values.
Append the caption to `labels[dbname]` for each one.

## DATA

- `_extract_label("Data/Extracts/a.hyper", {"Data/Extracts/a.hyper": ["Orders", "People"]})`
  returns `"'Data/Extracts/a.hyper' (Orders, People)"`. Without a match it returns
  `"'Data/Extracts/a.hyper'"`.
- Error messages list the labels joined by `", "`.

## Docs

`architecture.md`, Data flow: each `.twbx` gets one folder in the server temp folder, with one
subfolder per extract. When the workbook changes on disk, its whole folder is deleted at once.
This replaces "A replaced extract is deleted at once".

## TESTS

`tests/conftest.py`: add a factory fixture.

- `make_twbx(path, entries: dict[str, bytes], twb: str | None = "<workbook />") -> Path` writes a
  zip that holds `<stem>.twb` with `twb` (no `.twb` entry when `twb is None`), followed by the
  entries in order.

`tests/test_hyper_engine.py`:

- Replace `_write_twbx` with `make_twbx`. Change `_extract_of(path)` to read
  `context.hyper_extracts[key][2]["Data/Extracts/rich.hyper"]`. Update the comment
  "logs and the extract's subfolder" to describe the workbook's folder.
- New tests. They call `_resolve_hyper_path` and `_datasource_labels` directly, with byte
  entries such as `b"A"`, and start no Hyper:
  - a `.twbx` with two entries and no name: the `ValueError` lists both names with their
    captions. The `.twb` maps `Data\Extracts\a.hyper` (backslash) to "Orders", and maps
    `Data/Extracts/b.hyper` to "People" and to "People copy". Nothing was unpacked: the
    workbook has no entry in `context.hyper_extracts`, or its entry map is empty;
  - each name chosen: the returned file holds that entry's bytes. After resolving one name,
    the other entry is not in `context.hyper_extracts[key][2]`, and the workbook folder holds
    no file of it;
  - an unknown name, both with two extracts and with one: the error lists the available names;
  - a `.hyper` file with `extract_name`: the `ValueError` above ("extract_name applies only to
    a .twbx; …");
  - the `.twb` is unreadable (`"<workbook"`) or missing (`twb=None`): `_datasource_labels`
    returns `{}`, and the error lists names without captions;
  - names that clean to the same file, parametrized over `("../a.hyper", "a.hyper")` and
    `("a.hyper", "A.hyper")`: two different paths, each holding its own bytes;
  - the workbook changed on disk: unpack both entries, rewrite the `.twbx` with only the first
    one, bump its mtime, and resolve it. Both old files and the old workbook folder are gone,
    and the new file exists.
- The existing tests in `tests/test_hyper_engine.py` and
  `test_resolve_hyper_path_keeps_crafted_entry_inside` in `tests/test_project_dir.py` keep
  passing unchanged, apart from the helper changes above.

Slow or integration tests: none (the project defines no markers).
