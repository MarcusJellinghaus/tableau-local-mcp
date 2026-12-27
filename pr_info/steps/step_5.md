# Step 5: Command `describe`: reading, exit codes, output; workbook and datasource sections

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 5 only. Add the command
`tableau-local-mcp describe <file>` (issue #126, D8–D12, D16) with the workbook and datasource
sections; sheets, dashboards and actions follow in step 6. Tests first. One commit.

## WHERE

- Create `src/tableau_local_mcp/describe/command.py`, `src/tableau_local_mcp/describe/markdown.py`.
- Change `src/tableau_local_mcp/__main__.py`: `_COMMANDS["describe"] =
  "tableau_local_mcp.describe.command"`.
- Change `README.md` (a section for `describe`; the places that name only `check`: file
  access, project folder, file tree), `docs/architecture/architecture.md` (the lines about
  commands), `tests/LLM_TEST_PLAN.md` (the line saying `describe` is not an MCP tool: it is a
  command only, so no case covers it).

## WHAT

```python
# describe/command.py
def run(argv: list[str]) -> int: ...

# describe/markdown.py
def _describe_markdown(root: etree._Element, title: str) -> str: ...
def _datasource_section(root: etree._Element, ds: etree._Element) -> list[str]: ...
def _parameters_section(root: etree._Element) -> list[str]: ...
def _sorted_by_name(items, name, internal): ...   # D11: by name, equal names by internal name
```

## HOW

- `command.py` imports only `argparse`, `io`, `sys`, `pathlib`, `lxml`,
  `workbook_io._read_twb_bytes`, `workbook_io._UNREADABLE`, `workbook_io._unreadable`,
  `twb_writer.xml_parser` and `describe.markdown` (D16). The forbidden contract of step 1
  guards it.
- `markdown.py` uses the readers of `describe/datasources.py` and
  `datasource_info._read_datasource`; connection values only through `datasource_info`.
- One item per line, never cut; `_fit` and `_wrap` are not used.

Output (each section only when it has items):

````
# demo.twbx

Saved by Tableau 2026.1.0, file format 18.1

## Datasource demo
- connection: textscan demo.csv
- extract: on

### Fields
- Amount: measure, real, format "#,##0.00"
- Profit Ratio: calculated measure, real

### Calculated fields
#### Profit Ratio
- real
```
SUM([Profit]) / SUM([Amount])
```
#### Amount (bin)
- integer, bin of Amount, size 10

### Sets
- East Coast: manual
  - East
  - North
- Top Regions: top 10 of Region by SUM([Amount])

### Custom SQL
#### Orders (conn A)
```sql
SELECT …
```
- Initial SQL (conn A): set, text not shown

## Parameters
- Target: real, value 10, range 0 to 100, step 5
- Level: string, value "Low", list
  - Low
  - High
````

- Title: the file name only (`Path(given).name`), so the output doesn't depend on the folder.
- Order (D11): datasources, fields, calculated fields, sets and parameters by name, equal
  names by internal name; set members sorted by value; parameter list values in file order.
- References in set definitions and bins are shown by caption (`_shown_formula`, D10).
- The text of Initial SQL is never printed.

## ALGORITHM

```
class _Parser(argparse.ArgumentParser):
    def error(self, message):            # argparse's own prints usage + error: two lines
        print(f"{self.prog}: {message}", file=stderr); raise SystemExit(2)   # one line

run(argv):
    parser = _Parser(prog="tableau-local-mcp describe", description=(
        "Describe a saved Tableau workbook (.twb, .twbx) as Markdown on stdout. Exit code "
        "0: success; 2: a usage error or a file that is missing, a folder, of another "
        "type or unreadable."))                          # as checks/command.py
    parser.add_argument("file", help="The .twb or .twbx file to describe.")
    args = parser.parse_args(argv)                       # usage error: exit 2
    reason = missing / folder / not .twb or .twbx, as checks/command.py
    if reason: print(f"{given}: {reason}", file=stderr); return 2
    try: root = etree.parse(BytesIO(_read_twb_bytes(path)), xml_parser()).getroot()
    except _UNREADABLE as e: print(str(_unreadable(given, e)), file=stderr); return 2
    text = _describe_markdown(root, Path(given).name)        # built fully before any output
    reconfigure stdout utf-8, newline "\n" (when a TextIOWrapper); write text; return 0
```

## DATA

`_describe_markdown` returns the Markdown text, lines joined with `"\n"`, ending in one `"\n"`.

## TESTS

- `tests/describe/test_describe_command.py` (new):
  - exit 0 on `demo.twbx` and on a `.twb`; stdout holds the Markdown, stderr is empty;
  - exit 2 with one stderr line and empty stdout for: a missing file, a folder, a `.csv`, a
    `.twb` with broken XML, a `.twbx` that is no ZIP, a `.twbx` without a `.twb`, no
    argument, two arguments (these two through `_Parser.error`: `run` raises
    `SystemExit(2)`, and stderr is the one line `tableau-local-mcp describe: <message>`);
  - through a subprocess (`python -m tableau_local_mcp describe <file>`, without
    `PYTHONIOENCODING`/`PYTHONUTF8`, as `tests/checks/test_check_command.py` does): stdout
    bytes are UTF-8 with LF only, no `\r`: a datasource caption with an emoji (set by an
    XML edit on a copy of `demo.twbx`) appears in stdout as its UTF-8 bytes (not in a sheet
    name: sheet sections come in step 6);
  - after `run`, in a subprocess: `tableau_local_mcp.server`, `tableau_local_mcp.app`,
    `tableau_local_mcp.tools` and `tableauhyperapi` are not in `sys.modules`.
- `tests/describe/test_describe_markdown.py` (new):
  - the sections of `demo.twbx`; order by name with a repeated caption;
  - the same text for one workbook copied into two folders, edited the same way by the
    server's tools and saved by `tableau_save_workbook` in each;
  - adding one calculated field gives a small diff (`difflib`): only a few lines added, none
    removed, and among them the field's `### Fields` item and its `####` heading (the type
    line, code fences and formula under it can't name the field);
  - a connection whose caption, server or file name holds a password, user name or token:
    none of it appears; an Initial SQL text doesn't appear;
  - custom SQL queries appear in full, as code blocks;
  - a workbook (built in `tmp_path` from a copy of `demo.twbx`, by the server's tools or XML
    edits) with a manual set whose members are stored unsorted, a top-N set, a bin with a
    size, a range parameter with a step and a list parameter: the Sets, bin (under
    `### Calculated fields`) and Parameters lines appear; the set members are listed sorted
    by value; the list parameter's values keep file order (not sorted); the references in
    the top-N set and the bin show by caption, not as stored references (D10, D11).
- Slow or integration tests: the subprocess cases in
  `tests/describe/test_describe_command.py`.
