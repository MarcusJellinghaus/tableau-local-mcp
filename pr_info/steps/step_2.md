# Step 2 — `tableau_add_encoding` writes a dimension on Tooltip as `ATTR`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Write the tests first, then the code. One commit: tests, implementation, checks passing.
Replacing an existing `none:` and the custom tooltip text are step 3, not this step.

## WHERE

- New core module `src/tableau_local_mcp/tooltip_refs.py`
- `src/tableau_local_mcp/field_refs.py` — `_resolve_sheet_field`
- `src/tableau_local_mcp/tools/encodings.py` — `tableau_add_encoding`, `AddEncodingInput`
- `.importlinter` — add `tooltip_refs` to the layer row of `worksheet_xml`
- `docs/architecture/architecture.md` — bullet for `tooltip_refs.py`, its import rule
  (`tooltip_refs` → `field_lookup` and `formula_text`), and `extra_prefixes` in the
  `field_refs.py` bullet
- Tests: `tests/tools/test_tooltip_dimensions.py` (new), `tests/schema_cases/cases_marks.py`,
  `tests/schema_cases/reply_cases_marks.py`, `tests/description_snapshot.json`,
  `tests/reply_snapshot.json`

## WHAT

`tooltip_refs.py` (module docstring: the references a field gets on Tooltip, shared by the
encoding and tooltip tools):

```python
_AGGREGATED = ("attr", "usr", "min", "max")  # base prefixes that replace a dimension's none:

def _is_dimension(info: dict[str, Any]) -> bool
    # column_elem.tag == "column", not _is_group(col), col.get("role") != "measure"

def _aggregation_off(view: etree._Element) -> bool
    # view.find("aggregation") has value "false" or "0"

def _attr_info(info: dict[str, Any]) -> dict[str, Any]
    # {**info, "derivation": "Attribute"}

def _tooltip_info(
    info: dict[str, Any], ds_name: str, view: etree._Element, aggregation: str | None
) -> tuple[dict[str, Any], list[str]]
    # the info to write on Tooltip and the reply notes
```

`field_refs._resolve_sheet_field(root, text, ds, *, ds_param, extra_prefixes=())`: passes
`{*_PREFIX_TO_DERIVATION, *extra_prefixes}` to `_check_prefix` when `extra_prefixes` is
given, else the default (keeps today's message on every other caller).

## HOW

In `tableau_add_encoding`:

- `info = _resolve_sheet_field(root, params.field_name, ds, ds_param=True,
  extra_prefixes=("attr",) if tag == "tooltip" else ())`.
- After the existing measure-aggregation line:
  `if tag == "tooltip": info, tip_notes = _tooltip_info(info, ds_name, view, agg)`.
- `ref = info["qualified_ref"]` after that; `tip_notes` go into `_reply` after the
  dependency notes. `_add_dependencies(view, ds, [info])` then writes the column instance
  with derivation `Attribute` / `User` / `Min` / `Max`.
- `AddEncodingInput.aggregation` description: append one short sentence, e.g.
  `"On Tooltip a dimension takes min or max, else ATTR."` Keep it short (shared
  `TOOL_LIST_LIMIT`).

## ALGORITHM (`_tooltip_info`)

```
label = column caption or internal name
if info.base_prefix == "attr": return _attr_info(info), [attr_note(label)]   # typed, also when off
if not _is_dimension(info) or info.prefixes != ("none",) or _aggregation_off(view): return info, []
col, sfx = info.column_elem, info.suffix
if _is_aggregated(col): return _field_info(col, ds_name, ("usr",), sfx), []
if aggregation in ("min", "max"): return _field_info(col, ds_name, (aggregation,), sfx), []
notes = [attr_note(label)] + ([agg_note(aggregation)] if aggregation else [])
return _attr_info(_field_info(col, ds_name, ("attr",), sfx)), notes
```

Notes (short, one sentence each):
- `attr_note`: `"Put on Tooltip as ATTR(<label>), which shows * when a mark covers several values."`
- `agg_note`: `"Aggregation '<agg>' doesn't apply to a dimension on Tooltip; only min and max do."`

## DATA

`_tooltip_info` returns `(info dict of _field_info, list[str])`. References written, e.g.
`[federated.sales].[attr:Region:nk]`, `[federated.sales].[attr:Order Date:ok]`,
`[...].[min:Region:nk]`, `[...].[usr:<calc>:nk]`.

## TESTS

`tests/tools/test_tooltip_dimensions.py` (new; `BASE_TWB` from `schema_cases.schema_case`,
fixtures `write_twb`, `run_tool`; assert exact `tooltip/@column` and the column instance's
`derivation`, `name`, `type`):
- Region on Tooltip → `[attr:Region:nk]`, derivation `Attribute`, type `nominal`; reply
  `Added tooltip attr:Region:nk on 'Sheet 2'.` plus the ATTR note.
- Order Date → `[attr:Order Date:ok]`, type `ordinal`.
- typed `none:Region:nk` → `attr:`.
- `aggregation="min"` / `"max"` → `min:Region:nk` / `max:Region:nk`, derivations `Min` / `Max`.
- `aggregation="sum"` → `attr:` plus the aggregation note.
- an aggregated calculated dimension (add a column, e.g. formula
  `IF SUM([Amount]) > 0 THEN "a" ELSE "b" END`, `role='dimension'`, `datatype='string'`)
  → `usr:...:nk`, derivation `User`, no correction note.
- aggregation switched off (`<aggregation value='false' />` and `'0'`) → `none:Region:nk` as today.
- typed `attr:Region:nk` on Tooltip → written as typed with `Attribute`, also when aggregation is off.
- typed `attr:Region:nk` on Color → refused (`ToolFailure`, unknown prefix).
- Color, Detail with Region unchanged (`none:Region:nk`).
- a measure (`Amount`) and `Profit Ratio` on Tooltip unchanged.

Schema and reply cases:
- `cases_marks.py`: a case `add_encoding-tooltip_dimension` (Region on Sheet 2's Tooltip,
  xpath on `[attr:Region:nk]`); the schema test also proves it adds no checker finding.
- `reply_cases_marks.py`: a reply case with the ATTR note.
- Regenerate `tests/description_snapshot.json` (`UPDATE_TOOL_SNAPSHOT=1`) and
  `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), review the diffs, rerun without
  the variables.

Slow / integration tests: none; the tool-list size test (`tests/test_mcp_client.py`) must
stay within `TOOL_LIST_LIMIT`.
