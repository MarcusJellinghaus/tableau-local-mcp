# Step 2: read_xml, show a part

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`. Implement step 2 only,
> tests first. Follow `.claude/CLAUDE.md`. `search` belongs to step 3: do not add it here.

## WHERE

- `src/tableau_local_mcp/twb_writer.py`, `datasource_info.py`
- `src/tableau_local_mcp/tools/read_xml.py` (new), `server.py` (registration import)
- `tests/test_project_dir.py` (`EXTRA_ARGS`)
- Tests and docs listed below

## WHAT

`twb_writer.py`:

```python
def numbered_text(
    tree: etree._ElementTree,
) -> tuple[list[str], dict[etree._Element, tuple[int, int]]]:
    """The written lines of the tree as it is, and each element's first and last line (1-based)."""
```

`_write_node` gets an optional `spans` dict and records the `out` indexes before and after each
element. `serialize` and `numbered_text` share the code that builds `out`. Output of `serialize`
stays byte for byte the same.

`datasource_info.py`: `_CONNECTION_ATTRS = ("class", "filename", "server", "port", "dbname",
"server-ds-friendly-name")`. The order is that of `ConnectionInfo`'s fields, and `_read_datasource`
builds `ConnectionInfo` from it, so there is one list.

`tools/read_xml.py`:

```python
class ReadXmlInput(ToolInput):
    file_path: WorkbookPath
    worksheet_name: str | None = None
    dashboard_name: str | None = None      # stories included
    data_source_name: str | None = None    # caption or internal name, also Parameters
    part: str | None = None                # top-level element by XML name
    first_line: int | None = None          # ge=1

def _local(name: str) -> str                      # name without `_.fcp.X.true...` / `_.fcp.X.false...` and namespace
def _hide(root: etree._Element) -> None           # in place, on a copy
def _find_part(root, params) -> list[etree._Element]
def _cut(texts: list[str]) -> int                 # how many entries fit one reply
async def read_xml(params: ReadXmlInput) -> str
```

Every field has a `Field(description=...)`; keep them short (`TOOL_LIST_LIMIT`).

## HOW

- `@mcp.tool(annotations=tool_labels(read_only=True, destructive=False, idempotent=True))`.
- Worksheet and dashboard: `sheet_lookup._worksheet_named` / `_dashboard_named`.
- Data source: direct children of `<datasources>`, caption or `name`, exact first, then ignoring
  case. The refusal lists them.
- `part`: direct children of the root whose `_local(tag)` equals it; all matches are shown. The
  refusal lists the parts this workbook has.
- Fingerprint names: `fingerprints.fingerprint_names`.
- Unsaved edits: `_tree_hash(tree) != context.disk_state[_check_path(path)][1]`.
- Limits: `STOP_CHARS`, `STOP_LINES` from `reply_stop`.
- Docstring (becomes the client description), short: use only if the other tools don't show what
  is needed; XML of one part, written in Tableau's style (do not promise "exactly as in the
  file"); secrets hidden; long results are cut, `first_line` continues.

## ALGORITHM

Hiding, for every element of the copy (`root.iter("*")`), names compared through `_local`
(both the `true` and the `false` prefix are stripped, so a `false`-prefixed `connection` element or
attribute is hidden too):

```
connection:        attr in _CONNECTION_ATTRS -> _shown_value(attr, v), "(hidden)" if that is "" and v isn't
                   every other attr -> "(hidden)"
named-connection:  caption -> _shown_value("caption", v) or "(hidden)"
repository-location: every attr -> _shown_value(attr, v), "(hidden)" as above
customization, and setting under instance-settings: value -> "(hidden)"
then the fingerprint attributes of the root -> "(hidden)"
```

Tool:

```
refuse unless exactly one of the four part inputs is set (message names them)
tree = _parse_workbook(path); copy = deepcopy(tree); _hide(copy.getroot())
lines, spans = numbered_text(indent_copy(copy))
entries = [(n, lines[n-1]) for each part for n in its span if n >= (first_line or 1)]
no entries -> ToolFailure naming the part's last line
kept = entries[:_cut(texts)]; join head notes, lines and closing note
```

`_cut` counts each line as at most 4,000 characters, keeps room for the notes, and always keeps
the first entry.

## DATA

Reply text, in this order:

- `Includes unsaved edits.` only when there are some.
- When a shown line is over 4,000 characters: a sentence naming the line and saying that the rest
  of the line after the first 4,000 characters is cut off and `first_line` can't show it.
- The XML lines.
- Only when cut: `lines 205-1104 of 5230 shown; continue with first_line=1105`. The numbers count
  lines of the whole workbook; `of` is the last line of the part.

## TESTS

`tests/test_twb_writer.py`: `numbered_text` lines equal `serialize` output; spans of nested,
empty and multi-line-text elements.

`tests/tools/test_read_xml.py`:

- Each part, from a `.twb` and a `.twbx` (parametrized); a story; `Parameters`; a data source by
  caption and by internal name; unknown names, including an unknown `part`.
- No part, and two parts.
- A long part: the closing note, and the rest through `first_line`; `first_line` past the end.
- A `.twb` written as one line is shown as indented lines.
- An unsaved edit is shown, with the first line.
- Secrets do not appear: extract connection, map source, prefixed tag, `false`-prefixed
  `connection` element and attribute, extension setting,
  customization value, Initial SQL, fingerprint value. Attribute names stay.
- A line over 4,000 characters gets the sentence.
- The file removed on disk while edits are in memory: the edited tree is still shown.
- The file bytes and the cached tree are unchanged afterwards.

Also update:

- `tests/test_project_dir.py`: add `"read_xml": {"worksheet_name": "Sheet 1"}` to `EXTRA_ARGS`.
  `read_xml` refuses a call without a part before `_parse_workbook`, so without it the
  outside-path and `.csv` tests fail.
- `tests/test_tool_failures.py`: `("read_xml", "read_xml", {}, "worksheet_name")` in `CLIENT_CASES`.
- `EXPECTED_TOOL_COUNT` 66 -> 67 in `tests/test_server.py` and `tests/test_mcp_client.py`.
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`: run `tests/test_tool_snapshot.py`
  with env var `UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without it.

Slow or integration tests: none.

## Docs

- `README.md`: every tool count 66 -> 67, and a `read_xml` line under "Metadata & Inspection Tools".
- `docs/architecture/architecture.md`: tool count; `tools/read_xml.py`; `numbered_text` in the
  `twb_writer.py` line; under "Rules", how `read_xml` hides values (connection allow list
  `_CONNECTION_ATTRS`, the other hidden values, hidden before shown).
- `docs/scope.md`: verb `read`, "show what is in the file".
- `docs/workbook-structure.md`: a call such as `read_xml(worksheet_name?, …)` under
  "Find and read". Calls must match the tool's inputs (`tests/test_workbook_structure.py`).
- `tests/LLM_TEST_PLAN.md`: case `READ-11` in the READ table (level `full`), e.g. "How does
  demo.twbx store Sheet 1 in its XML?", and a Coverage row for `read_xml`.
- `.claude/skills/tableau_ui_test/SKILL.md`, section 4 "Something is wrong": read the XML with
  `read_xml` if the server's tools are available; keep the present way as fallback.
