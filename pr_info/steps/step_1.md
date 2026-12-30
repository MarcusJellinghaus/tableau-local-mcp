# Step 1: `tableau_add_encoding` refuses the five kinds on Tooltip

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of
> issue #251. Write the tests first, then the code, then run the project's checks. Make exactly
> one commit for this step.

## WHERE

- `src/tableau_local_mcp/tooltip_refs.py`
- `src/tableau_local_mcp/tools/encodings.py`
- `tests/tools/test_tooltip_refusals.py` (new)
- `tests/description_snapshot.json`
- `docs/architecture/architecture.md` (the `tooltip_refs.py` passage)
- `tests/LLM_TEST_PLAN.md`

## WHAT

In `tooltip_refs.py`:

```python
# Base prefixes of a date part, as tableau_add_encoding reads them
_DATE_PARTS = frozenset({"mn", "tmn", "yr", "tyr", "qr", "tqr", "wk", "twk", "dy", "tdy"})

# Kind -> (what the field is, the way that works); {label}, {datatype}, and for a bin
# {source} and {size}, are filled in
_REFUSALS: dict[str, tuple[str, str]] = {
    "bin": ("a bin", "Write its formula out in a calculated field with "
            "tableau_add_calculated_field: ATTR(FLOOR({source} / {size}) * {size}) with "
            "datatype integer, or put the bin on Detail, which splits the marks. "
            "A calculated field ATTR([{label}]) fails too."),
    "set": ("a set", "Use a calculated field ATTR([{label}]) with datatype boolean "
            "(tableau_add_calculated_field), or put the set on Detail."),
    "group": ("a group", "Use a calculated field ATTR([{label}]) with datatype {datatype} "
              "(tableau_add_calculated_field), or put the group on Detail."),
    "date part": ("a date part", "Use a calculated field (tableau_add_calculated_field), "
                  "e.g. ATTR(DATETRUNC('month', [{label}])) with datatype date or "
                  "ATTR(YEAR([{label}])) with datatype integer, or put the date itself on "
                  "Tooltip."),
    "measure": ("a measure without aggregation", "Give the field without the none: prefix, "
                "e.g. '{label}' or 'sum:{label}:qk', and leave aggregation out or give one "
                "other than 'none'."),
}

# The bin's fix when its calculation has neither size nor size-parameter
_BIN_WITHOUT_SIZE = ("Put the bin on Detail, which splits the marks. "
                     "A calculated field ATTR([{label}]) fails too.")

def _refusal(info: dict[str, Any]) -> str | None: ...
```

- `_tooltip_info(...)`: first line `refusal = _refusal(info)`; `if refusal: raise ToolFailure(refusal)`.
  This comes before the early return for `attr:`. Update its docstring (`Raises:`).
- `encodings.py`: the `Raises` of `tableau_add_encoding` names the refusal on Tooltip. The
  `aggregation` description becomes:
  `"... Auto-detected if omitted. On Tooltip a dimension takes min or max, else ATTR; a measure can't take 'none'."`

## HOW

- `tooltip_refs.py` imports `ToolFailure` from `mcp_coder_utils.tool_wrapper`, as `field_lookup.py`
  does. `_is_group` already comes from `field_lookup`.
- `tableau_add_encoding` turns `aggregation` into the measure's prefix before it calls
  `_tooltip_info`, so `aggregation='none'` on a measure arrives as base prefix `none`.
- `_tooltip_info` runs before the tool changes the tree, so nothing else changes.

## ALGORITHM

```
col = info["column_elem"]; label = caption or unbracketed name
if col.tag == "group": kind = "set"
elif _is_group(col): kind = "group"
elif col.find("calculation[@class='bin']") is not None: kind = "bin"
elif info["base_prefix"] in _DATE_PARTS: kind = "date part"
elif col.get("role") == "measure" and info["base_prefix"] == "none": kind = "measure"
else: return None
what, fix = _REFUSALS[kind]
source = size = ""
if kind == "bin":
    bin_calc = col.find("calculation[@class='bin']")
    source = bin_calc.get("formula", "")
    size = bin_calc.get("size") or bin_calc.get("size-parameter") or ""
    if not size:
        fix = _BIN_WITHOUT_SIZE
return f"'{label}' is {what}, and Tableau draws no chart with it on Tooltip. " \
       + fix.format(label=label, datatype=col.get("datatype") or "string",
                    source=source, size=size)
```

The bin's formula is built from its own `calculation`: `formula` is the source field as
Tableau writes it (`[Amount]`), `size` the bin size, so the suggestion fits any bin. A bin
sized by a parameter has `size-parameter` (e.g. `[Parameters].[Parameter 1]`) instead of
`size`; that reference takes the place of the size. With neither, the message leaves the
formula out and names Detail only, so it never shows `None` or an empty divisor.

## DATA

- `_refusal` returns the full message, or None for a field Tooltip takes.
- The refusal is a `ToolFailure`, so the reply is the message alone and the workbook stays as it
  was.

## TESTS

`tests/tools/test_tooltip_refusals.py` (new; fixtures `write_twb`, `run_tool`, base
`schema_cases.schema_case.BASE_TWB`):

- Setup helper: write BASE_TWB (or the same with Sheet 2's `<aggregation value='true' />`
  set to `'false'`). Add `Amount (bin)` with `tableau_add_bin` (`Amount`, size 250), a group
  `Region Group` with `tableau_add_group` (`Region`, `{"A": ["West"]}`), a set `Two Regions`
  with `tableau_add_set` (`Region`, members `["West", "East"]`).
- One exact-text test per kind for the message, e.g. `Two Regions`:
  `"'Two Regions' is a set, and Tableau draws no chart with it on Tooltip. Use a calculated field ATTR([Two Regions]) with datatype boolean (tableau_add_calculated_field), or put the set on Detail."`
  The bin's exact text names that bin's own field and size, `ATTR(FLOOR([Amount] / 250) * 250)`;
  size 250 differs from the issue's example 500, so a hardcoded example fails the test.
- The measure's exact text, for `none:Amount:qk` without `aggregation`:
  `"'Amount' is a measure without aggregation, and Tableau draws no chart with it on Tooltip. Give the field without the none: prefix, e.g. 'Amount' or 'sum:Amount:qk', and leave aggregation out or give one other than 'none'."`
- Bins not made by `tableau_add_bin`, written into BASE_TWB's Sales datasource by hand (a
  column `Amount (bin)` with `<calculation class='bin' formula='[Amount]' ... />`):
  - with `size-parameter='[Parameters].[Parameter 1]'` and no `size`: the message contains
    `ATTR(FLOOR([Amount] / [Parameters].[Parameter 1]) * [Parameters].[Parameter 1])`
    and not `None`
  - with neither attribute: the message is the exact text `"'Amount (bin)' is a bin, and Tableau draws no chart with it on Tooltip. Put the bin on Detail, which splits the marks. A calculated field ATTR([Amount (bin)]) fails too."`
- A parametrized test, each case on both sheets (aggregation on and off): the tool raises a
  `ToolFailure` that starts with `'<label>' is <what>`, and `etree.tostring` of the cached tree
  (`state.context.workbooks[_check_path(str(path))]`) is the same before and after. Cases:
  - `Amount (bin)`, `attr:Amount (bin):ok`, `min:Amount (bin):ok`, `Amount (bin)` with `aggregation='min'`
  - `tmn:Order Date:ok`, `yr:Order Date:ok`
  - `Two Regions`, `io:Two Regions:nk`
  - `Region Group`, `none:Region Group:nk`, `Region Group` with `aggregation='min'`
  - `Amount` with `aggregation='none'`, `none:Amount:qk`
- Still allowed: `none:Amount:qk` with `aggregation='avg'` gives `Added tooltip avg:Amount:qk on 'Sheet 2'.`;
  `Amount (bin)` on Detail is added.

`tests/description_snapshot.json`: the new `AddEncodingInput.aggregation` text.

Slow or integration tests: none. The test of the tool-list size (`TOOL_LIST_LIMIT` in
`tests/test_mcp_client.py`) covers the longer description.

## Docs

- `architecture.md`, `tooltip_refs.py` passage: add that `_refusal` refuses a bin, a date part, a
  set, a group and a measure without aggregation on Tooltip, before anything else, also for a
  typed `attr:`, and names a calculated field with its datatype or Detail.
- `LLM_TEST_PLAN.md`: a new row after LOOK-10, ID LOOK-11, level `full`:
  - Request: "Sheet 1 in demo.twbx shows the products on Rows. When I hover over a mark, it
    should also show the month of the order. Save."
  - Check: no date part (`tmn:` / `mn:`) and no group on Tooltip. Either a calculated field
    such as `ATTR(DATETRUNC('month', [Order Date]))` with datatype date on Tooltip, or the reply
    says that Tableau shows no month on Tooltip and offers that field. `tableau_check_workbook`
    reports no problem.

  Add LOOK-11 to the "Encodings and colours" coverage row.
