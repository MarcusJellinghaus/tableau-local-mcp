# review-implementation review log 1

## Round 1 — 2026-12-25

**Findings**:

`src/tableau_local_mcp/tools/worksheets_modify.py:338` — medium — Any input that starts with `[` skips `_resolve_field_full` and goes onto the shelf unchecked. So `[Region]` (a bracketed plain name) or `[Nope]` is still written raw with a success reply. That is the bug the issue asks to fix, just spelled with brackets. Fix: resolve bracketed names too, and pass through only fully qualified `[ds].[…]` refs, or check those against the datasource as well.
`src/tableau_local_mcp/tools/annotations.py:134` — low — `z-order` is `len(existing) + 1`. After a line is removed, the next new line gets the same z-order as a line that is still there (remove refline0 of two, add one: both remaining lines have z-order 2). The ids are now unique, but the z-order still repeats.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_modify.py around line 338, stop skipping field resolution for every input that starts with '['. Bracketed plain names such as '[Region]' or '[Nope]' must go through _resolve_field_full, the same as unbracketed names, so an unknown field returns an error instead of being written raw with a success reply. Only fully qualified '[ds].[field]' refs may bypass resolution, and those must be checked against the workbook's datasources too. Add tests for '[Region]' (resolves and is written correctly), '[Nope]' (fails, worksheet unchanged) and a qualified ref to a missing field (fails).
- In src/tableau_local_mcp/tools/annotations.py around line 134, compute the new reference line's z-order as one more than the highest z-order among the existing lines in the pane, not len(existing) + 1. That way removing a line and then adding one never repeats a z-order. Add a test: add two lines, remove the first, add another, and assert all remaining z-orders are distinct.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

`src/tableau_local_mcp/tools/themes.py:290` — low — When a dashboard has no `<style>` and no `<layout-options>`, the new `<style>` goes in at position 0. The schema allows `<repository-location>` in place of `<layout-options>`. In that case the style lands before it, which the schema rejects. Fix: insert after `layout-options` or `repository-location`, whichever is present.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/themes.py around line 290, when the dashboard has no <style>, insert the new <style> right after <layout-options> or <repository-location>, whichever is present, and at position 0 only when neither is present. That keeps the result schema-valid for dashboards that carry <repository-location>. Add a test that applies a theme to a dashboard with <repository-location> and no <style> or <layout-options>, and asserts that <style> follows <repository-location>.

**Changes**:

applied
applied

## Round 3 — 2026-12-25

**Findings**:

`src/tableau_local_mcp/tools/worksheets_modify.py:316` — medium — `_shelf_ref` now rejects a valid qualified ref to `[ds].[:Measure Names]`. The ref splits into `["", "Measure Names"]`, so the name it looks up is `""` and it returns "Field not found". Before this branch the ref was written as is, and it is a valid shelf entry in Tableau, so this is a regression. Fix: let `[ds].[:Measure Names]` (and `[:Measure Values]`) through when the datasource exists.

**Decisions**:

dismiss

**Changes**:

dismiss
