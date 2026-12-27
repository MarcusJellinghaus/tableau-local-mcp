# Step 5 — Details of a field in `tableau_list_fields` and `tableau_list_calculated_fields`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 5 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/sheets.py` — new `_compute_using` (also used by step 10;
  `describe/sheets.py` never imports `field_parts` or `markdown_sheets`, which import it)
- `src/tableau_local_mcp/describe/field_parts.py` — new `_detail_lines`, which imports
  `_compute_using` from `describe/sheets.py`; first docstring line no longer says "only
  the command shows"
- `src/tableau_local_mcp/tools/workbook.py` — `tableau_list_fields` (with `name`)
- `src/tableau_local_mcp/tools/calc_fields.py` — `tableau_list_calculated_fields` (with
  `name`)
- `docs/architecture/architecture.md` — `describe/field_parts.py` sentence
- New `tests/tools/test_field_details.py`; `tests/describe/test_describe_sheets.py` for
  `_compute_using`
- `tests/description_snapshot.json` (regenerated)

## WHAT

```python
# describe/sheets.py
def _compute_using(table_calc: etree._Element | None) -> list[str]:
    """The fields a table calculation computes along, as stored chains.

    Returns:
        ``ordering-field`` as one chain, else the ``field`` of each ``<order>`` child,
        else ``[ordering-type]`` when it is set and not ``Field``; [] without one.
    """

# describe/field_parts.py
def _detail_lines(root: etree._Element, ds: etree._Element, key: str) -> list[str]:
    """The details of one field that are set: hidden, folder, description, aliases,
    group members, compute using; [] when none is set or the field has no column."""
```

## ALGORITHM (`_detail_lines`)

```
col = _datasource_fields(ds).get(key); None -> []
"hidden" if col hidden; f"folder: {folder}" from _folders(ds)
desc = _readable_text(root, _runs_text(col.find("desc")), _instance_columns(root)) -> f'description: "{desc}"'
aliases -> _wrap("aliases", [f"{v} → {a}" ...]); each group -> _wrap(f"group {g}", members)
using = _compute_using(col.find("calculation/table-calc")) -> "compute using: " + labels joined
labels: field part of each chain (_split_chain), looked up in {f.key: f.label for f in _read_fields(ds)}, else unbracketed
```

## HOW

- `tableau_list_fields`, with `name`: each match becomes
  `"\n".join([_field_details(f), *_detail_lines(root, ds, f.key)])`.
- `tableau_list_calculated_fields`, with `name`: same with key `_unbracket(calc.internal)`.
- Both use the same function, so both show the same lines. The overviews (without
  `name`) are unchanged. Every match of `name` gets its details.
- Description: run text only, never links (`_runs_text`); `_readable_text` from
  `describe/markdown_sheets.py` names field references by caption.
- Docstrings of both tools: one clause, e.g. "and, when set, hidden, folder, description,
  aliases, group members and compute using".

## DATA

```
Region: internal [Region], dimension, string
hidden
folder: Geography
description: "Sales region"
aliases (2): East → Ost, West → Westen
group East+West (2): East, West
compute using: Category, Region
```

## TESTS

- `tests/tools/test_field_details.py`, each set with the tool, read back with `name`:
  hidden (`tableau_hide_field`), description (`tableau_set_field_description`), aliases
  (`tableau_add_alias`), folder (`tableau_organize_folders`), group members
  (`tableau_add_group`), compute using with one and with several fields
  (`tableau_add_table_calculation` `addressing`) in `tableau_list_calculated_fields`;
  `tableau_list_fields` and `tableau_list_calculated_fields` show the same detail lines
  for a group; a `name` that matches several fields (e.g. two fields with a
  description each) → every match gets its own detail lines, below its own details
  line; a field with none of them → reply as short as today; an overview without
  `name` unchanged; a long alias list wraps (no line over `LINE_CHARS`).
- `tests/describe/test_describe_sheets.py`: `_compute_using` on `ordering-field`,
  `<order>` children, `ordering-type='Rows'`, none.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
