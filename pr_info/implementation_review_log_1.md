# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/annotation_xml.py:227 — medium — A text value sent as a JSON number (e.g. `rows_position: [2023]`) becomes the float `2023.0` under the `list[str | float]` type. It is then written as bucket `"2023.0"`, so on a string field holding "2023" the note is silently invisible. Fix: format whole numbers without `.0`, or refuse numbers for a text shelf. This is analytical: pydantic's union coercion was not probed.
src/tableau_local_mcp/palette_xml.py:211 — medium — `_palette_name` uses `_field_caption`, which returns the whole ref when the field has no name or isn't found. Custom colours on a Measure Names colour field (which decision 4 explicitly covers) create a workbook palette named `[federated.x].[:Measure Names]`, and the reply repeats that name.
src/tableau_local_mcp/annotation_xml.py:28 — medium — `_named_ds` is a copy of `palette_xml._named_ds` (palette_xml.py:169), and `xml_helpers._field_caption` (xml_helpers.py:439) inlines the same lookup. All three modules can import from `xml_helpers`, so one shared helper there would remove the duplication (DRY).
src/tableau_local_mcp/annotation_xml.py:115 — low — `len(parts) > 3` counts colons in a field name as extra parts. A text field such as `none:Region: East:nk` is refused as "a table calculation", and `len(parts) == 3` at line 131 refuses it too. `_shelf_column` at line 74 already handles colons in names with `":".join(parts[1:-1])`.
src/tableau_local_mcp/tools/encodings.py:164 — low — The angle refusal always says "is a dimension". `_is_aggregated_ref` also rejects continuous dates and unaggregated measures, so for those fields the stated reason is wrong.
src/tableau_local_mcp/tools/formatting.py:527 — low — `_drop_worksheet_background` re-implements `_remove_if_empty`, which is defined in the same module at line 207.

**Decisions**:

tasks

- src/tableau_local_mcp/annotation_xml.py:227 — when a position value arrives as a float that is a whole number (e.g. 2023.0), write the bucket as its integer form ("2023"), not "2023.0". Add a test where a numeric value aimed at a text field gives bucket "2023".
- src/tableau_local_mcp/palette_xml.py:211 — make `_palette_name` produce a readable name when the colour field is Measure Names, or any field with no caption, instead of the raw ref `[federated.x].[:Measure Names]`. For example, strip the datasource and brackets to get 'Measure Names'. Use that same name in the reply. Add a test for custom colours on a Measure Names colour field.
- Move the named-datasource lookup into one shared helper in src/tableau_local_mcp/xml_helpers.py. Have annotation_xml.py (`_named_ds`, line 28), palette_xml.py (`_named_ds`, line 169) and `xml_helpers._field_caption` (line 439) use it, and delete the copies.
- src/tableau_local_mcp/annotation_xml.py:115 and :131 — split the shelf ref the way `_shelf_column` does at line 74: the first part is the derivation, the last is the type, and everything between is the field name joined back with ':'. Field names with colons (e.g. `none:Region: East:nk`) must no longer be refused as table calculations. Add a test for a field name that contains a colon.
- src/tableau_local_mcp/tools/encodings.py:164 — make the angle refusal message state the actual reason `_is_aggregated_ref` rejected the field: a dimension, a continuous date, or an unaggregated measure. If the reason can't be told apart, use a general message such as 'is not an aggregated measure'. Update or add tests for the message.
- src/tableau_local_mcp/tools/formatting.py:527 — replace the body of `_drop_worksheet_background` with a call to the existing `_remove_if_empty` (line 207), or remove the function and call `_remove_if_empty` directly.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

tests/test_mcp_client.py:187 — medium — `TOOL_LIST_LIMIT` goes up from 88_000 to 89_000 (commit 3b886b1, the rebase fix). The issue says "Shorten existing descriptions in the same step", and summary.md says the test should keep passing "without raising the limit". This budget is shared with #177 and #194. Shorten the descriptions this PR touches instead, or record the owner's approval for the raise.
src/tableau_local_mcp/tools/formatting.py:222 — low — `_write_gridlines` deletes every `stroke-size` and `line-visibility` format in the `gridline` rule, not only the ones that hide lines. A user's own settings (for example `stroke-size='2'` or `line-visibility='on'` set in Tableau) are lost when `hide_gridlines` is set for one direction or turned off. With a single direction, the other direction loses its custom style. Only remove formats with value `0` or `off`, or the ones whose `scope` is being rewritten.

**Decisions**:

tasks

- tests/test_mcp_client.py:187 — set `TOOL_LIST_LIMIT` back to 88_000. Then shorten the tool descriptions this branch added or changed (grid lines in tableau_set_axis, tableau_add_annotation, pie angle, colour palette and background options) until the tool-list test passes under 88_000.
- src/tableau_local_mcp/tools/formatting.py:222 — in `_write_gridlines`, stop removing every `stroke-size`/`line-visibility` format in the `gridline` rule. Remove only the formats that hide lines (value `0` or `off`) for the scope being rewritten, so user formats like `stroke-size='2'` and the other direction's style are kept. Add a test: a gridline rule with a custom `stroke-size='2'` on one direction keeps it after `hide_gridlines` is set for the other direction and after it is turned off.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
