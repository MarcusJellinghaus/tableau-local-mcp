# review-plan review log 2

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:22 — medium — `_Use.direct`, `_Use.via` and `_Ref.owner` are added in step 2, but nothing reads them until steps 3 and 5. No other code reads `.direct`, `.via` or `.owner` either. CI runs `vulture src tests … --min-confidence 60`, which flags unread dataclass fields (`vulture_whitelist.py` already has one such entry, `custom_value`). So vulture likely fails on steps 2–4 (analytical, not probed). Add each field in the step that first reads it, or have the step 2 tests assert on them.
pr_info/steps/step_2.md:95 — medium — The skip rules are untested. Step 2 skips `<connection>`, `<windows>`, `<thumbnails>` and `<metadata-records>`, but its TESTS item only covers the `<datasource-dependencies>` copies. These skipped parts hold bare or qualified field names, for example the connection's `<cols><map key='[Amount]' …>` and the window's `<card param='[federated.x].[none:Region:nk]'>`. If one of them is wrongly read, it gives a false use, and the issue lists window state as "not a use". Add a TESTS case: a field that appears only in a connection map, window state and a thumbnail has no use.
pr_info/steps/step_2.md:77 — low — A sheet's context datasource is the first one in `view/datasources`. Tableau often lists `Parameters` there, so a bare chain on a sheet would resolve against Parameters. Skip `Parameters` when choosing the context.
pr_info/steps/step_2.md:92 — low — Every groupfilter `expression` is labelled Top N. A condition filter (`function='filter'`) has an `expression` too and would be mislabelled. Limit the Top N label to the order or end groupfilter.
pr_info/steps/step_1.md:57 — low — `_resolve_chain` indexes `names[ds]` with the element that `_stored_parts` returns, but `names` is keyed by datasource name. Use `names[ds.get("name")]`.
pr_info/steps/step_3.md:28 — low — Step 3 doesn't say whether the plain `<Caption>` placeholder regex runs on the percent-decoded link text. The issue says to decode first; state that it does, as `_chains` does.

**Decisions**:

tasks

- pr_info/steps/step_2.md:22 — Don't add `_Use.direct`, `_Use.via` and `_Ref.owner` in step 2. Move each field to the step that first reads it (steps 3 and 5) and update those step files, so vulture doesn't flag unread dataclass fields on steps 2–4.
- pr_info/steps/step_2.md:95 — Add a TESTS case to step 2: a field that appears only in a `<connection>` cols map, in `<windows>` card state and in `<thumbnails>`/`<metadata-records>` has no use.
- pr_info/steps/step_2.md:77 — When choosing a sheet's context datasource from `view/datasources`, skip `Parameters` and take the first other datasource. Add a test where `Parameters` is listed first.
- pr_info/steps/step_2.md:92 — Label a groupfilter `expression` as Top N only on the order/end groupfilter, not on a condition filter (`function='filter'`). Label condition filters as such, and add a test that tells the two apart.
- pr_info/steps/step_1.md:57 — In `_resolve_chain`, look up `names[ds.get("name")]` instead of `names[ds]`, because `names` is keyed by datasource name and `_stored_parts` returns the element.
- pr_info/steps/step_3.md:28 — State that the plain `<Caption>` placeholder regex runs on the percent-decoded link text, the same way `_chains` does, as the issue requires.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
