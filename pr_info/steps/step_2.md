# Step 2: guard test, then `docs/workbook-structure.md` and the README links

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 2 test-first: write
`tests/test_workbook_structure.py` and see it fail because the page is missing, then create
`docs/workbook-structure.md` from the draft in issue #244 with the edits listed here, until the
test passes. Then link the page from the README. One commit.

## WHERE

- `tests/test_workbook_structure.py` (new)
- `docs/workbook-structure.md` (new)
- `README.md`

## WHAT

### Test: `tests/test_workbook_structure.py`

```python
"""The tool calls on docs/workbook-structure.md match the tools.

A call is written `name(input, input?)` without the `tableau_` prefix; `?` marks an optional
input, a closing `…` stands for more inputs. The tools are read from tool_snapshot.json, which
test_tool_snapshot.py keeps equal to the registered tools.
"""

PAGE: Path        # REPO / "docs" / "workbook-structure.md"
SNAPSHOT: Path    # Path(__file__).with_name("tool_snapshot.json")
_CALL: re.Pattern[str]  # r"`([a-z_]+)\(([^`()]*)\)`"

def _inputs(tool: dict[str, Any]) -> dict[str, bool]:
    """{input name: required} of the tool's input model."""

def test_tool_calls_match_tools() -> None: ...
```

### Page: `docs/workbook-structure.md`

Precondition: the body of issue #244 holds the draft in a ```` ````markdown ```` block at its end.
Fetch it with `github_issue_view(number=244, body_file=".scratch/issue_244_body.md")`. If the
body has no such block, write one line to `pr_info/.blocked.txt` and stop. Copy the block's
content (without the fence) to `docs/workbook-structure.md`, then delete the scratch file.

Edits to the draft (adapt, don't rewrite; keep its order: overview, sections per part, then the
tool tables):

1. **"worksheet" at first use:** the first sentence of the intro gets the plain explanation in
   brackets, e.g. "which data it uses, its worksheets (one chart or table each) and how the
   dashboards are laid out". Check "aggregation" too: its first use must carry "(how it is
   summarised)", as in section 2. "Sheet" only where dashboards are meant too.
2. **Reading notes** of "Tools for each part": replace "Only the key inputs are listed. `?`
   marks an optional one, `…` means there are more." with: "Calls are written
   `<tool>(<input>, <input>?)`: `?` marks an optional input, a closing `…` means the tool has
   more inputs. Only the key inputs are listed. In "Find and read", a call shows only the
   inputs used in that column, without a closing `…`. `tests/test_workbook_structure.py` checks
   the calls against the tools." The placeholders in angle brackets keep `_CALL` from matching
   the example, so the test never looks up a tool named `tool`.
3. **Closing `…`** where the tool has more inputs than listed (`filepath`, `datasource_name`,
   and the `worksheet_name` / `dashboard_name` named at the top of the two "Change a …" tables
   don't count). The "Find and read" table keeps its calls (e.g. `list_fields()`,
   `describe_workbook()`, `list_filters()`) without a closing `…`: the reading note of edit 2
   says that a call there shows only the inputs used in that column.
   - `save_workbook(create_backup?)` → `save_workbook(create_backup?, discard_edits?)`
   - add `, …` before the closing bracket of: `modify_calculated_field(field_name, new_formula)`,
     both `set_field_properties(field_name, new_name?)` (group and bin rows),
     `add_set(set_name, field_name, members?, top_n?, top_by_field?)`,
     `create_combo_chart(…)`, `duplicate_worksheet(…)`, `add_relative_date_filter(…)`,
     `create_dashboard(…)`, `add_action(…)`, `modify_worksheet(…)`, `set_color_palette(…)`,
     `set_worksheet_title(…)`, `set_worksheet_size(…)`, both `modify_dashboard(…)`,
     `add_dashboard_filter(…)`, `add_dashboard_object(…)`, `add_dashboard_container(…)`,
     `set_dashboard_size(…)`, `apply_theme(…)`
4. **State of `main`:** describe the tools as they are on `main` when this step runs. If the
   test reports a name or input that #235, #236, #237 or #243 changed, correct the page to match
   the snapshot. If `tests/tool_snapshot.json` shows a way to place a legend on a dashboard
   (#236 merged), drop "a legend as its own zone (#236)" from "What has no tool yet" and add the
   tool to "Change a dashboard".

Keep: the note at the top that the examples come from a demo workbook not in this repo; the
short tool names without `tableau_`; the sentence that #245 will change the names.

### README links: `README.md`

Two `edit_file` replacements:

1. Intro, the sentence "What belongs in it: [Scope](docs/scope.md)." gets a second sentence
   after it:

   > How a workbook is built, and which tool changes which part:
   > [Workbook structure](docs/workbook-structure.md).

2. "Project Structure", the `docs/` line becomes:

   ```
   ├── docs/               # Architecture notes, scope page (scope.md), workbook structure (workbook-structure.md), quality loop (quality-loop.md)
   ```

## HOW

- The test imports only `json`, `re`, `pathlib.Path` and `typing.Any`; it does not import the
  server, so it runs in milliseconds.
- Write the ellipsis in Python as the literal character `"…"`, as other tests in the repo do;
  ruff does not select RUF001.
- Errors are collected in a list and asserted as `errors == []`, so one run shows every mismatch.

## ALGORITHM

```
tools = json of SNAPSHOT; calls = _CALL.findall(page text); assert calls
for name, args in calls:
    tool = tools.get("tableau_" + name) or error "no such tool"
    for arg in stripped parts of args.split(","), skipping "" and "…":
        key = arg without trailing "?"; error if key not in _inputs(tool)
        error if _inputs(tool)[key] (required) == arg.endswith("?")
assert errors == []
```

`_inputs`: `schema = tool["inputSchema"]`; the model is
`schema["$defs"][schema["properties"]["params"]["$ref"].rsplit("/", 1)[-1]]`; return
`{name: name in model.get("required", []) for name in model["properties"]}`.

## DATA

- `_inputs` returns `dict[str, bool]`: input name → required.
- Error strings: `"<name>: no such tool"`, `"<name>: no input <key>"`,
  `"<name>: <key> is required"` / `"<name>: <key> is optional"`.

## TESTS

- Test files: `tests/test_workbook_structure.py` (new).
- Slow or integration tests: none.
