# Step 3: one colour per measure in `tableau_set_color_palette`

> **LLM prompt:** Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`. Steps 1 and 2 are done. Write the tests first, then the code. Run the project's checks; all pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/palette_xml.py`: `_measure_colors`, `_sheets_showing`
- `src/tableau_local_mcp/tools/encodings.py`: the new path in `tableau_set_color_palette`, the `custom_colors` description
- `README.md`: the line of `tableau_set_color_palette`

## WHAT

```python
# palette_xml.py
def _measure_colors(root: etree._Element, field: str, pairs: list[tuple[str, str]]) -> None:
    """Write one <map> per (measure ref, colour) into the colour entry of Measure Names.

    field is the sheet's colour ref, '[ds].[:Measure Names]'. The entry lives in the
    mark rule of that datasource, keyed by '[:Measure Names]'.
    """

def _sheets_showing(root: etree._Element, field: str, refs: list[str]) -> list[str]:
    """Names of the worksheets coloured by field that show one of refs, in file order.

    A sheet without a filter that lists the measures counts: it can show any measure.
    """
```

## HOW

- `_measure_colors` uses `_ref_parts`, `_ref_datasource` and `_ds_mark_rule`. It doesn't call `_new_encoding` or `_palette_encoding`, which drop the existing maps, and it copies no column-instance. Test for a missing entry with `is None`: an lxml element without children is falsy.
- `_sheets_showing` uses `_color_field`, `filter_xml._measure_names_filter` and `filter_xml._shown_measures` with `key=str`; only membership counts there.
- `tableau_set_color_palette`, after it has found `table`:
  - the existing `field = _color_field(table) if wants_palette else None` and the palette branch under `if field is not None` keep their `wants_palette` condition, so a call with only `mark_color` never rewrites the sheet's palette entry;
  - only the new path reads the colour field unconditionally: if `custom` is given, `mn_field = _color_field(table)`;
  - if `mn_field` ends with `"].[:Measure Names]"`: `filt = _measure_names_filter(view)`. When `filt` is None, `shown = None` and `_shown_measures` isn't called, since it needs a non-None `filt`; otherwise `shown = _shown_measures(view, filt, label)`, which is None for "all" or "all except";
  - `label(ref)` is `_instance_label(root, *_ref_parts(ref), _instance_columns(root))`, as in `_set_measures`.
- When `shown` is not None (the new path), it replaces the existing `if field is not None` palette branch: that branch is skipped, also when `wants_palette` is True (two or more colours), so there is no `_palette_encoding`, no `<preferences>` write and no `reverse=`. Only `_measure_colors` and the mark colour from `params.mark_color` apply:
  - `palette_name` with `custom_colors` → `Give either palette_name or custom_colors, not both.`, for any number of colours. The early check `Give either palette_name or several custom_colors, not both.` (today run before the workbook is read, for `len(custom) > 1`) moves after `shown` is known and applies only on the old path (`shown` is None), so the new message is reachable and its test pins it;
  - wrong length → `'<sheet>' shows <n> measures; give one color each, in this order: <labels>.`;
  - `colors = custom[::-1] if params.reverse else custom`, then `_measure_colors(root, mn_field, list(zip(shown, colors)))`;
  - no `reverse=` attribute and nothing in `<preferences>`;
  - the mark colour is only `params.mark_color`; the first custom colour isn't the mark colour;
  - `palette_type` has no effect.
- Otherwise the tool works exactly as today: `palette_name`, a theme's `mark_palette`, and plain lists on Measure Names sheets without a listing filter.
- Mind the order: today `mark_color` and `wants_palette` are computed before the workbook is read. Keep the "No changes specified" check where it is, and decide the mark colour after `shown` is known.
- `custom_colors` description, kept short for `TOOL_LIST_LIMIT`. Draft: "List of #RRGGBB colors. On a sheet colored by Measure Names that lists its measures: one per measure, in their order. Otherwise, without mark_color, the first color also sets the mark color; two or more need a field on Color and can't come with palette_name."

## ALGORITHM

```
_measure_colors(root, field, pairs):
    ds_part, instance = _ref_parts(field); ds = _ref_datasource(root, f"[{ds_part}]", field)
    rule = _ds_mark_rule(ds); enc = the rule's encoding with attr 'color' and field == instance
    if enc is None: enc = SubElement(rule, "encoding", attr="color", field=instance, type="palette")
    listed = {ref for ref, _ in pairs}; remove every enc/map whose bucket text, without its quotes, is in listed
    for ref, color in pairs: map = SubElement(enc, "map", to=color); SubElement(map, "bucket").text = f'"{ref}"'
```

Appending keeps any `<color-palette>` before the maps, as the schema wants.

## DATA

- Reply: `Set colors on '<sheet>': <label> <#color>, <label> <#color>.`, then `_also("changes", others)`. `others` are the names from `_sheets_showing`, without this sheet, each in quotes as today.

## TESTS

- `tests/test_palette_xml.py`, `_measure_colors`:
  - a new entry with one map per measure in pair order;
  - maps of measures not listed stay;
  - an entry with `palette=`, `reverse=` and a nested `<color-palette>` keeps them, with the maps after the `<color-palette>`;
  - a second call replaces the maps, never doubles them.
- `tests/test_palette_xml.py`, `_sheets_showing`: a sheet showing another measure isn't named; a sheet without a listing filter is named.
- New `tests/tools/test_measure_colors.py`, on a chart made with `tableau_create_worksheet` (step 2):
  - two colours land on the right measures, in the order of `measure_filter`, and also after `tableau_modify_worksheet` changes the order;
  - `reverse`;
  - one colour on a one-measure chart is a map, not the mark colour;
  - `mark_color` sets the mark colour;
  - wrong length → the refusal names the measures in order;
  - `palette_name` with `custom_colors` → refused;
  - nothing in `<preferences>`;
  - the exact reply, with "Also changes" naming only sheets that share a measure;
  - `palette_name` still replaces the whole entry, maps included;
  - `custom_colors` on a Measure Names sheet without a listing filter is still a plain palette (the existing test in `tests/tools/test_color_palette.py` stays green).
- Schema case in `tests/schema_cases/cases_marks.py`: a workbook with maps validates. If the case form can't hold a prepared chart, check the schema in `test_measure_colors.py` with the project's schema helper.
- A reply case for the new path next to the other reply cases of `tableau_set_color_palette`; regenerate `tests/reply_snapshot.json` and the tool snapshots, review, then rerun without the variables.
- Slow or integration tests: none.
