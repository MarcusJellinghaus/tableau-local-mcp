# Step 1: read the Measure Names filter in `filter_xml.py`

> **LLM prompt:** Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`. Write the tests first, then the code. Behaviour doesn't change in this step. Run the project's checks; all pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/filter_xml.py`: two new functions after `_shown_measure_order`
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `_set_measures` calls them

## WHAT

```python
def _measure_names_filter(view: etree._Element | None) -> etree._Element | None:
    """The view's <filter> whose column ends with '].[:Measure Names]', or None."""

def _shown_measures(
    view: etree._Element, filt: etree._Element, key: Callable[[str], str]
) -> list[str] | None:
    """The measures the sheet shows, in order: full refs without quotes, e.g. '[ds].[sum:Amount:qk]'.

    None when the filter's top groupfilter isn't 'union' or 'member' ("all",
    "all except"): its members don't tell what the sheet shows.
    """
```

## HOW

- `filter_xml` stays in its layer: it imports nothing new from the package. `key` (the readable name, used for the alphabetical rest) is passed in by the caller, as `_shown_measure_order` already takes it.
- `_set_measures` keeps its messages and behaviour. It replaces its own search for the filter and its reading of the members by the two calls. It still reads `level` from the first member groupfilter, in one line.
- `worksheets_modify.py` must end with fewer lines than today (600), so that step 2 has room for its text changes.

## ALGORITHM

```
_measure_names_filter: next(f for f in view.findall("filter") if f.column endswith "].[:Measure Names]"), None if view is None or nothing is found
_shown_measures:
    top = filt.find("groupfilter")
    if top is None or top.function not in ("union", "member"): return None
    members = [g.member.strip('"') for g in filt.iter("groupfilter") if g.function == "member"]
    return _shown_measure_order(view, filt.column, members, key)
```

## DATA

- `_measure_names_filter` returns the `<filter>` element or None.
- `_shown_measures` returns a list of full refs, each once, in the order the sheet shows them, or None.

## TESTS

- `tests/test_filter_xml.py`:
  - `_measure_names_filter`: finds the filter among other filters; None without one, and for `view=None`.
  - `_shown_measures`: order follows the `<manual-sort>`, the rest alphabetical by `key`; one `member` groupfilter; None for `level-members` ("all") and for `except`.
- The existing tests of `tableau_modify_worksheet` with `measure_filter` (for example `tests/tools/test_measure_order.py`) guard that nothing changed.
- Slow or integration tests: none.
