# Step 6: files only the server's parser refuses (decision 15)

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 6 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_6.md`:
> `read_package` parses with the server's limits first and falls back to `huge_tree`;
> a file only the fallback reads gives a `server-refuses` warning. Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/checks/read.py`: `_parser(huge)`, `read_package`.
- New test: `tests/checks/test_check_server_parser.py`.

## WHAT

```python
def _parser(huge: bool) -> etree.XMLParser:
    # the server's options (twb_writer.xml_parser): remove_blank_text=False,
    # strip_cdata=False, resolve_entities=False, no_network=True; plus huge_tree=huge
```
The options are written out here, not imported: `checks/` imports nothing else from the
package.

## HOW

- Parse with `_parser(False)`. On `XMLSyntaxError`, parse again with `_parser(True)`:
  - succeeds → `Finding("warning", "server-refuses", "workbook", "the server can't read
    this file: <first reason>")` and the checks run on that tree;
  - fails → the `unreadable` problem with the first reason, as before.
- The MCP tool turns this warning into a problem (step 8); the command prints it as a
  warning.

## ALGORITHM

```
try: root = parse(data, _parser(False))
except XMLSyntaxError as first:
    try: root = parse(data, _parser(True)); found.append(server-refuses warning(first.msg))
    except damage error: return None, entries, found + [unreadable(first)]
```

## DATA

One extra finding kind: `server-refuses`, severity `warning`.

## TESTS

`tests/checks/test_check_server_parser.py` (build the large values in the test; they are
not committed):
- a CDATA section, an attribute value and a comment each over 10,000,000 characters →
  one `server-refuses` warning and no `unreadable` problem;
- ordinary element text of that size → no finding;
- broken XML → `unreadable` problem, no `server-refuses` warning.

Slow or integration tests: none.
