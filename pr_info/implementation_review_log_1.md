# review-implementation review log 1

## Round 1 — 2026-12-29

**Findings**:

`src/tableau_local_mcp/tools/encodings.py:120` — low — `_drop_legends` checks only `<color>`/`<size>`/`<shape>` elements for fields still in use, not the old `<encoding attr='color' …>` form. So `tableau_add_encoding` can remove the legend of a field that another pane still holds in the old form, which breaks the rule "remove only when no pane has it on that encoding". Fix: also collect `<encoding>` elements whose `attr` maps to `tag`.

`src/tableau_local_mcp/tools/dashboard_objects.py:230` — low — `legend_type` is checked before the inputs are. An invalid `legend_type` given with `parameter_name` or `field_name` returns "Invalid legend type" instead of the wrong-combination message that names all three forms.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/encodings.py `_drop_legends` (around line 120): when collecting fields still in use on an encoding, also include old-form `<encoding attr='…' field='…'>` elements whose `attr` maps to the same encoding as `tag` (color/size/shape), so a legend is removed only when no pane holds the field on that encoding in either form. Add a test where one pane holds the field in the old `<encoding attr='color'>` form and another pane's encoding is changed via tableau_add_encoding, and check that the legend is kept.
- In src/tableau_local_mcp/tools/dashboard_objects.py (around line 230): validate the input combination (parameter_name / field_name / legend_type) before checking the `legend_type` value, so an invalid `legend_type` passed with `parameter_name` or `field_name` returns the wrong-combination message that names all three forms. Add a test for this case.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-29

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
