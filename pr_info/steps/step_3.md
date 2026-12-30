# Step 3: The check reports the five kinds as `tooltip-unsupported`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of
> issue #251. Steps 1 and 2 are done. Write the tests first, then the code, then run the
> project's checks. Make exactly one commit for this step.

## WHERE

- `src/tableau_local_mcp/checks/references.py`
- `src/tableau_local_mcp/checks/report.py`
- `tests/checks/test_tooltip_check.py`
- `tests/checks/test_check_hints.py`
- `docs/architecture/architecture.md` (the `tooltip_findings` passage)

## WHAT

In `checks/references.py`:

```python
# Derivations of a date part; Tableau draws no chart with one on Tooltip
_DATE_PARTS = frozenset({
    "Month", "Month-Trunc", "Year", "Year-Trunc", "Quarter", "Quarter-Trunc",
    "Week", "Week-Trunc", "Day", "Day-Trunc",
})

def _is_bin(column: etree._Element) -> bool: ...          # calculation class 'bin'
def _tooltip_problems(sheet: etree._Element) -> list[tuple[str, str]]: ...  # replaces _tooltip_dimensions
```

- `tooltip_findings(root)` builds one `Finding("problem", kind, owner, message)` per pair from
  `_tooltip_problems`. Docstring: the fields on Tooltip that Tableau draws as an empty sheet.

In `checks/report.py`:

```python
"tooltip-unsupported": (
    "tableau_remove_encoding with encoding_type='tooltip'; this clears the whole Tooltip shelf"
),
```

## HOW

`checks/` imports nothing from the tool modules: `_is_group` of `references.py` already exists,
`_is_bin` and `_DATE_PARTS` are new and local. `run.py` needs no change, because it already calls
`tooltip_findings`.

## ALGORITHM

```
for tip in sheet .//pane/encodings/tooltip: ds, name = split tip's column
    inst = instances.get((ds, [name])); col = copies.get((ds, inst.column if inst else [name]))
    if inst is None: if col is a group: yield unsupported "group [name]"; continue
    if col is a group: continue                                   # group-form reports it
    d = inst.derivation
    bin -> "bin"; d == "InOut" -> "set"; d in _DATE_PARTS -> "date part";
    d == "None" and role measure -> "measure without aggregation";
    d == "None" and role dimension -> ("tooltip-dimension", today's message)
```

## DATA

- `_tooltip_problems` returns `[(kind, message)]` in the order of the Tooltip fields.
- New-kind message: `f"{what} [{name}] is on Tooltip, where Tableau draws no chart for it"`,
  `what` being `bin`, `set`, `date part`, `measure without aggregation` or `group`. Example line:
  `worksheet 'Sheet 1': set [io:Two Regions:nk] is on Tooltip, where Tableau draws no chart for it → tableau_remove_encoding with encoding_type='tooltip'; this clears the whole Tooltip shelf`
- `tooltip-dimension` keeps its message and hint, now without bins.

## TESTS

`tests/checks/test_tooltip_check.py`:

- Add `_INSTANCES` entries:
  - `bin`: a column copy with `<calculation class='bin' formula='[Amount]' size='500' ... />` and an `attr:` instance
  - `bin-none`: the same with a `none:` instance
  - `set`: an `io:` instance, derivation `InOut`
  - `month`: `tmn:Order Date:ok`, derivation `Month-Trunc`
  - `group-direct`: the group column copy only, no instance; the tooltip is `[Region (group)]`
- Add a helper `_unsupported_findings(text)` for kind `tooltip-unsupported`.
- New tests:
  - one exact line with the hint (set)
  - a parametrized test: bin as `attr:`, bin as `none:`, set, month, `none:Amount:qk` (moved
    here out of `test_aggregated_fields_measures_and_groups_are_not_reported`), the direct
    group; each reported once under `tooltip-unsupported`
  - a bin as `none:` gives no `tooltip-dimension` finding
  - a group as `none:` gives no `tooltip-unsupported` finding (`group-form` reports it)
  - a month on a sheet with aggregation off is reported
- In `test_aggregated_fields_measures_and_groups_are_not_reported`, drop the measure case. The
  other cases stay, now asserting no finding of either kind.

`tests/checks/test_check_hints.py`:

```python
def test_tooltip_unsupported(damage: Damage, run_tool: RunTool) -> None:
    _hinted("tooltip-unsupported", tableau_remove_encoding)
    # a month on Tooltip of Sheet 1: tooltip [DS].[tmn:Order Date:ok] plus its column instance
    # (derivation Month-Trunc) before VIEW_END; repaired by tableau_remove_encoding(tooltip)
```

Slow or integration tests: none.

## Docs

`architecture.md`, the `tooltip_findings` passage: two kinds now. `tooltip-dimension` is a
dimension other than a bin as `none:`; `tooltip-unsupported` is a bin, set, date part, measure
without aggregation or direct group, with the hint `tableau_remove_encoding`. A group through a
column instance is left to `group-form`.
