# Step 12: `tableau_list_tooltips`: one summary line

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_12.md`). Implement
> step 12 only:
> 1. Write the tests.
> 2. Rewrite `tableau_list_tooltips`:
>    - read the direct worksheets only;
>    - without a name: one summary line plus the names of the sheets with a custom
>      tooltip;
>    - with `worksheet_name`: the tooltip text and Viz in Tooltip.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/tooltips.py`
- New: `tests/tools/test_tooltips_compact.py`
- Modified: `tests/tools/test_tooltips.py` and other tests asserting `# Tooltips in`,
  `**Customized tooltip:**` or `**Default tooltip**`; `tests/tools/test_reply_sizes.py`;
  `README.md`

## WHAT

```python
@dataclass(frozen=True)
class _Tooltip:
    kind: str            # "custom" | "default" | "no view"
    text: str            # "" unless custom
    viz: list[str]       # sheets embedded through Viz in Tooltip

def _read_tooltip(ws: etree._Element) -> _Tooltip: ...   # today's three lookups, as data
def _tooltip_details(name: str, tip: _Tooltip) -> str: ...
```

## HOW

- Sheets come from `./worksheets/worksheet`.
- `_fit`, `_fit_groups` come from `reply_stop`.
- A custom tooltip that is empty or has no formatted text counts as custom, with its text
  shown as `(empty)` in the details.
- Today's three lookups map to `_Tooltip.kind` like this:
  - `<customized-tooltip>` → `"custom"`, its text;
  - a `<tooltip>` encoding with non-empty formatted text (today's "Tooltip encoding") →
    `"custom"`, with that text, so it stays readable in the details;
  - a table without either (with or without a tooltip style rule) → `"default"`;
  - no `<table>` → `"no view"`.

## ALGORITHM

```
tips = {name: _read_tooltip(ws) for direct worksheets}
if worksheet_name: matched sheets (case-insensitive, as today; missing -> raise with Available)
    return _fit([_tooltip_details(...)], sep="\n\n", hint="worksheet_name")
custom = names with kind "custom"; no_view = names with kind "no view"
default = n - len(custom) - len(no_view)
not custom and not no_view -> f"{n} worksheets, all with the default tooltip"
groups = [("custom tooltip", custom), ("no view", no_view)], empty groups left out
return _fit_groups(groups, head=f"{n} worksheets, {default} with the default tooltip", hint="worksheet_name")
```

## DATA

- `10 worksheets, all with the default tooltip`
- ```
  10 worksheets, 7 with the default tooltip
  custom tooltip (2): Sheet 1, Sheet 3
  no view (1): Sheet 4
  ```
- Details: `Sheet 1: custom tooltip`, then the text, then `Viz in Tooltip: Sheet 3`;
  `Sheet 2: default tooltip`; `Sheet 4: no view`.

## TESTS

`tests/tools/test_tooltips_compact.py`:
- all default: one line;
- some custom: the line plus their names and nothing else;
- a sheet without a view is listed under `no view` and not counted in the default
  number;
- a sheet whose tooltip text sits in a `<tooltip>` encoding (no `<customized-tooltip>`)
  is listed as custom, and `worksheet_name` shows its text;
- `worksheet_name` shows the text and the Viz in Tooltip sheet;
- a story's nested copies are not counted;
- above the stopping point (many custom sheets): ends after a complete name,
  `filter by worksheet_name`.

Add the `tableau_list_tooltips` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
