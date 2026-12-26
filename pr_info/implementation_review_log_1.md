# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/field_uses.py:69` — medium — `_SKIPPED` drops every `<relation>`, and `_custom_sql` (`field_uses.py:459`) only reads plain `<relation type='text'>` tags inside `<connection>`. Custom SQL that sits in the object-graph (`<properties><relation type='text'>`), or in a `<connection>` that stores it under a prefixed relation tag, is never read. A parameter used only there then counts as unused, and #108 relies on this search to avoid removing it. The existing `tableau_list_custom_sql` reads `.//relation[@type='text']` across the whole datasource. This is reasoned from the code, not measured: no stored sample has custom SQL in either form.
`src/tableau_local_mcp/field_uses.py:534` — low — `_indirect` also follows a parameter bound to the field through `source-field`. The sheets and dashboards that show that parameter are then reported as "Also reached through formulas" for the field, although they only use the parameter's value list.

**Decisions**:

tasks

- In src/tableau_local_mcp/field_uses.py, make _custom_sql (around line 459) read custom SQL from every <relation type='text'> anywhere in the datasource, matching how tableau_list_custom_sql uses .//relation[@type='text']. That covers relations under <properties>/object-graph and prefixed relation tags inside <connection>, not only plain relation tags directly in <connection>. Keep _SKIPPED (line 69) from hiding them. Add a test with a minimal sample datasource that uses a parameter only in object-graph custom SQL, and assert the parameter is reported as used.
- In src/tableau_local_mcp/field_uses.py _indirect (around line 534), stop following a parameter that is bound to the field only through source-field when it collects 'Also reached through formulas'. A parameter whose value list comes from the field is not a formula use, so the sheets and dashboards that show that parameter must not be reported as reaching the field through formulas. Report the binding as its own kind of use, or leave it out of the indirect list. Add a test with a source-field-bound parameter shown on a sheet, and assert that sheet is not listed as reached through formulas.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/field_uses.py:339` — low — An aggregated calculated measure has derivation `User`, so the label reads `Measure Values (user)`. The issue's example reply shows `Measure Values (as is)` for such a calc, so treat `User` like `None` here.
`src/tableau_local_mcp/field_uses.py:236` — low — `_instance_label` turns a `User` instance into `USER(Net)` in the `tableau_analyze_visuals` measure list. It should give the plain caption, as it already does for derivation `None`.
`src/tableau_local_mcp/field_reading.py:177` — low — `"format"` maps every sheet `<format field=…>` to "number format". Column widths (`attr='width'`) and hidden headers (`attr='display'`) then show up as `number format on <sheet>` in the "Also stored for it" line.
`src/tableau_local_mcp/tools/analysis_visuals.py:38` — low — `_instance_label` runs `_instance_columns(root)`, a walk of the whole workbook, once per measure of every sheet that uses Measure Values. Build the map once per call to `tableau_analyze_visuals`.

**Decisions**:

tasks

- In src/tableau_local_mcp/field_uses.py around line 339, treat derivation `User` the same as `None` when building the Measure Values label, so an aggregated calculated measure reads `Measure Values (as is)` as in the issue's example reply. Add or extend a test that asserts this label for an aggregated calc on Measure Values.
- In src/tableau_local_mcp/field_uses.py `_instance_label` (around line 236), return the plain caption for a `User` derivation instance, as it already does for `None`, so tableau_analyze_visuals lists `Net` rather than `USER(Net)`. Add a test assertion for a User-derivation measure in the measure list.
- In src/tableau_local_mcp/field_reading.py around line 177, stop mapping every sheet `<format field=…>` to "number format". Base the label on the `attr` value: only number-format attributes become "number format". Width (`attr='width'`), display/hidden-header (`attr='display'`) and other attributes get their own accurate labels or are left out. Add a test with a width or display format entry and assert it is not reported as a number format.
- In src/tableau_local_mcp/tools/analysis_visuals.py around line 38, build the `_instance_columns(root)` map once per tableau_analyze_visuals call and pass it into `_instance_label`, rather than walking the whole workbook again for each measure.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
