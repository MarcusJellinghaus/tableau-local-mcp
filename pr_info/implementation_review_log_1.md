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
