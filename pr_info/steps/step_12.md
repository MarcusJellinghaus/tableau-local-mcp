# Step 12 (D2): explicit `remove_all` in the five remove tools

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 section 6 ("Explicit all")
and this file. Implement step 12 only: tests first, then the code, then make every check
pass. One commit.

Tools: `tableau_remove_worksheet_filter`, `tableau_remove_datasource_filter`,
`tableau_remove_sort`, `tableau_remove_reference_line`, `tableau_remove_annotation`.
Today a missing name (and in three of them `""`) removes everything. Inputs keep their
current names (`field_name`, `refline_id`, `text_match`) until step 17.

## WHERE

- `src/tableau_local_mcp/models_common.py`: `RemoveAll` field type, `_removal_target`
- `tools/filters_worksheet.py` (596 lines: if it would pass 600, move a private helper
  only it uses into `filter_xml.py`), `tools/filters_datasource.py`, `tools/sorts.py`,
  `tools/annotations.py`
- `checks/report.py`: hints `filter`, `sort`, `datasource-filter` say "with field_name"
- `worksheet_xml.py`: the error "Old sorts on sheets …" names `remove_all=true`
- `tests/LLM_TEST_PLAN.md`: new case "Remove all filters from Sheet 1"

## WHAT

```python
RemoveAll = Annotated[bool, Field(default=False, description="True removes all; give no name then")]

def _removal_target(
    name: str | None, remove_all: bool, existing: list[str], what: str, name_input: str
) -> str | None:
    """The name to remove, or None for all.

    Raises:
        ToolFailure: name with remove_all (contradiction); neither, listing `existing`
            and naming remove_all; nothing there to remove.
    """
```

## ALGORITHM

```
name = name.strip() if name else None      # "" and spaces count as left out
if name and remove_all: refuse
if not existing: refuse "nothing to remove" (as today's errors)
if not name and not remove_all: refuse, listing existing (fields, ids, texts) + remove_all
return name (one) or None (all); the tool removes as today
```

Data source filters: "all" means all filters of the one data source picked. Reference
lines without an id are only reached with `remove_all`; the listing says so. Annotations:
`text` stays a "contains" match; the description says every annotation containing it goes.

## DATA

Replies as today. Refusal e.g. `Give field_name or remove_all=true. Filters on 'Sheet 1':
Region, Category.`

## TESTS

- New `tests/tools/test_remove_all.py`, parametrized over the five tools: name only;
  `remove_all` alone; name with `remove_all` refused; neither refused with the listing;
  `""` and `" "` count as left out; nothing there → error; annotation `" "` no longer
  matches every note with a space.
- Change the calls without a name in `tests/tools/test_filters_worksheet*.py`,
  `test_filters_datasource.py`, `test_sorts.py`, `test_annotations.py` and the checks
  hint tests (`tests/checks/`).
- Slow/integration: none.
