# Step 4: new reference checks (decision 3)

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 4 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_4.md`:
> add the reference checks of decision 3 to `checks/references.py`, one damaged-workbook
> test each, and clean tests for valid references. Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/checks/references.py` (split off `checks/actions.py` only if the
  file passes 600 lines).
- New test: `tests/checks/test_check_references.py`.

## WHAT

All are problems (decision 3), each with its own owner:

| Check | Elements | Kind |
|---|---|---|
| pages shelf | worksheet `table/pages` text and `pages/column` text | `pages` |
| datasource filters | `datasources/datasource/filter[@column]`: `[Name]` without a datasource, must be a field of that datasource | `datasource-filter` |
| `groupfilter` levels in filters | `filter//groupfilter[@level]`: the level is an instance or field of the filter's datasource | `filter` |
| `groupfilter` levels in sets | `datasource/group//groupfilter[@level]`, in that datasource | `set` |
| fields in actions | `[ds].[field]` chains in the percent-decoded `link/@expression` and in `param/@value`, except params `target`, `exclude`, `field-captions`, `special-fields` | `action` |
| target sheet of a `tsl:` link | the decoded name between `tsl:` and `?` is a worksheet or dashboard | `action` |

```python
def datasource_filter_findings(root, fields) -> list[Finding]
def set_findings(root, fields) -> list[Finding]
# pages and filter levels go into sheet_findings; action fields and tsl: target into action_findings
```

## HOW

- Reuse `_use_problem(ref, fields, instances)` for every `[ds].[field]` chain; action
  fields use the instances of all worksheets.
- Bare names (datasource filters, levels) are checked by `_bare_problem(name, ds, fields,
  instances)`: in `fields[ds]`, an instance name of that datasource, or built in.
- `tsl:` links are percent-decoded with `urllib.parse.unquote` before reading.
- URL placeholders without a datasource (`<Category>`) are captions: not checked.
  Highlight `field-captions`, folder items and a parameter's source field are left out.
- `check_root` calls the two new functions.

## ALGORITHM

```
for action in root.findall("actions/*") (and datasource actions):
    texts = [unquote(link expression)] + [param values not in the skip list]
    for chain in _REF.findall(text) with two names: _use_problem(...) → action finding
    if expression starts with "tsl:" and has "?": name = unquote(between) ∉ sheets|dashboards → finding
```

## DATA

`Finding("problem", kind, owner, message)`; messages follow today's style
(`[none:Region:nk] is used but not declared`, `unknown sheet or dashboard 'Gone'`).

## TESTS

`tests/checks/test_check_references.py`, with the `damage`/`damage_rich` fixtures from
`tests/conftest.py` and the snippets of `tests/check_samples.py`:
- one damaged workbook per row of the table above (unknown field on pages, datasource
  filter `[Gone]`, unknown filter level, unknown set level, unknown field in a filter
  action's `tsl:` link, in a URL action placeholder, in a highlight action param,
  `tsl:Gone?…`);
- clean: valid versions of each (a datasource filter `[Region]`, a percent-encoded valid
  link, a URL action with a caption placeholder `<Product>`, highlight `field-captions`
  with any text);
- the sample and `damage_rich()` still give no finding.

Slow or integration tests: none.
