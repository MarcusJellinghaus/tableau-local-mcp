# Summary — #166: labels from `tableau_create_worksheet` / `tableau_add_encoding` show in Tableau

## Problem

A `<text>` encoding in a pane only puts the field on the Label shelf. Tableau draws the
values on the marks only when the pane also has the mark-label setting. Tableau writes it as
the pane's last child:

```xml
<pane …>
  <view>…</view>
  <mark class='…' />
  <encodings><text column='…' /></encodings>
  <style>
    <style-rule element='mark'>
      <format attr='mark-labels-show' value='true' />
    </style-rule>
  </style>
</pane>
```

No module of the server writes `mark-labels-show` today.

## Design

- **One shared helper**, `_set_mark_labels(pane, show)` in `worksheet_xml.py`, shows or clears
  a pane's mark labels. Tool modules can't import each other, and `tools/encodings.py` is close
  to the 600-line limit, so the helper lives in the shared core module.
- **Show**: makes sure there is exactly one `<format attr='mark-labels-show' value='true'>` in the
  pane's `<style>/<style-rule element='mark'>`. Missing elements are created; a missing pane
  `<style>` is created with `_insert_in_order(pane, "style", _PANE_ORDER)`, which places it last.
  `_table_style_rule` is not used: it is for the table's `<style>` and would put a pane's
  `<style>` right after `<view>`, which is invalid there.
- **Clear**: removes every `mark-labels-show` format, then a `<style-rule>` left empty, then a
  pane `<style>` left empty. Other formats stay.
- **One code path for both**: always remove the existing `mark-labels-show` formats, then append
  one when showing. That covers "one `<format>` per attribute" and `false` → `true` without
  extra branches.
- Only the pane's `<style>` is touched, never the table's, so `tableau_set_color_palette` and
  `tableau_apply_theme` don't clash with it.
- **Callers**: the setting is written whenever a `<text>` encoding is written, whatever the mark
  type:
  - `tableau_create_worksheet` (`label`, and `measure_filter`, which sets the label to
    `[Multiple Values]` on the same code path)
  - `tableau_add_encoding` for types `label` and `text` (tag `text`)
  - `tableau_remove_encoding` for types `label` and `text` clears it in every pane whose text
    encoding it removed.
- The setting goes into the pane that gets the `<text>`: the first pane, as today. Known limit:
  on a combo chart the measure panes get no encoding, so the label probably stays invisible.
- `mark-labels-cull` is not written.
- No parameter or tool description changes: `tests/tool_snapshot.json` stays unchanged.
  Existing sheets are not repaired automatically; calling `tableau_add_encoding` with the label
  again fixes one.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/worksheet_xml.py` | New `_set_mark_labels(pane, show)` |
| `src/tableau_local_mcp/tools/worksheets_create.py` | Calls it after writing `<text>` |
| `src/tableau_local_mcp/tools/encodings.py` | `tableau_add_encoding` and `tableau_remove_encoding` call it |
| `docs/architecture/architecture.md` | `worksheet_xml.py` entry names the mark-label helper |
| `tests/test_worksheet_xml.py` | Helper tests |
| `tests/tools/test_worksheets_create.py` | Create with label (Bar, Line), without label, `measure_filter` |
| `tests/tools/test_encodings.py` | Add `label` / `text`, existing pane styles, remove |

No files or folders are created besides these plan files. Schema cases stay unchanged: the
existing `add_encoding-label`, `create_worksheet-encodings` and `create_worksheet-measure_filter`
cases already validate the new output against all three schemas; the exact form is asserted in
the unit tests.

## Steps

1. `_set_mark_labels` in `worksheet_xml.py`, with its tests and the architecture doc line.
2. `tableau_create_worksheet` writes the setting with a label and with `measure_filter`.
3. `tableau_add_encoding` writes the setting for `label` and `text`.
4. `tableau_remove_encoding` clears the setting for `label` and `text`.

## After merge (manual, in Tableau)

Labels show on: a Bar with label, a Line with label, a `measure_filter` grid, a Text-mark sheet,
a label added with `tableau_add_encoding`; and are gone after a label is removed.
