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

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:94 — medium — The plan never defines a place for references inside a datasource's own fields: a calculated field's or bin's `<calculation formula>`, a group's `column`, a set's groupfilter `level`. Under the "no entry" rule these become `other: calculation` or `other: groupfilter`. That labels known places as unknown and weakens the `other: <tag>` signal that the issue and #108 rely on. Add entries such as formula, bin, group and set definition to `_PLACES`, or give the place from the owner kind.
pr_info/steps/step_2.md:57 — medium — "`_known_fields` plus the direct `<group>` children" is built four times: `_field_names` (step_1.md:46), `_field_of` (here), the field/set name check in `_accepted_owners` (step_3.md:48) and `_targets` in the tool (step_6.md:46). #108 needs the same list too (issue: "#108 depends on it"). Plan one helper `_all_fields(ds) -> list[_Field]` in `field_uses.py` in step 1 and reuse it in all four places (DRY/KISS).
pr_info/steps/step_3.md:29 — low — Step 3 says the plain `<Caption>` placeholder regex also runs on the percent-decoded link text (`%3CRegion%3E`). No TESTS item covers that case: step_3.md:81 only tests a plain `<Region>`. Add a percent-encoded placeholder case.
pr_info/steps/step_3.md:35 — low — Step 2 already reads every non-formula attribute with `_CHAIN_RE`, so it already finds a Measure Names member such as `"[federated.x].[sum:Amount:qk]"` as a filter use (step_1.md:79 tests that `_chains` finds it). Step 3's separate member rule repeats this. Step 4 (step_4.md:29) must also suppress this generic read on Measure Values sheets, and the plan doesn't say so. Without that, the member is reported as both filter and Measure Values.

**Decisions**:

tasks

- pr_info/steps/step_2.md:94 — Give references inside a datasource's own fields a known place instead of `other: <tag>`: a calculated field's formula, a bin's formula, a group's `column` and a set's groupfilter `level`. Take the place from the owner kind (formula, bin, group, set definition), and add a TESTS case for each so none of them ends up as `other: calculation` or `other: groupfilter`.
- pr_info/steps/step_1.md:46 — Plan one helper `_all_fields(ds) -> list[_Field]` in `field_uses.py` that returns `_known_fields` plus the direct `<group>` children. Then change `_field_names` (step_1.md:46), `_field_of` (step_2.md:57), the field/set name check in `_accepted_owners` (step_3.md:48) and `_targets` (step_6.md:46) to call it instead of building the list again.
- pr_info/steps/step_3.md:81 — Add a TESTS case for a percent-encoded placeholder (`%3CRegion%3E`) in link text, and check that it is found as a use of `Region`.
- pr_info/steps/step_3.md:35 / step_4.md:29 — Report each Measure Names member once. Either drop step 3's separate member rule and relabel the generic `_CHAIN_RE` read, or have step 4 say that the generic filter read is skipped for members on Measure Values sheets. Add a TESTS case: a member on a Measure Values sheet gives one Measure Values use and no filter use.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

I found one high-severity gap in the plan. The other issue requirements map to steps that test them.

pr_info/steps/step_6.md:80 — high — The grouped reply is the main new output of step 6: `used in N places` and sheets grouped by their places, e.g. `rows, filter (2 sheets): P, Q` (ALGORITHM at step_6.md:57-60, DATA at step_6.md:71-78). No TESTS item checks it. There is no case where two sheets with the same places share one line with a count and all names, and no case where sheets with different places get separate lines. Nothing checks the count in the first line either. Add a test that builds the issue's example reply (P and Q on rows and filter, MV, Net2) and asserts those lines.

**Decisions**:

tasks

- pr_info/steps/step_6.md:80 — Add a TESTS item for the grouped reply that builds the issue's example: sheets P and Q both use the field on rows and filter, plus MV and Net2 with different places. Assert the first line reads `used in N places` with the right count. Assert P and Q share one line, `rows, filter (2 sheets): P, Q`. Assert that MV and Net2, whose places differ, each get their own line.

**Changes**:

applied
applied

## Round 4 — 2026-12-26

**Findings**:

`pr_info/steps/step_2.md:35` — medium — Step 2 adds `_Ref.caption`, but nothing reads it until step 3's caption match (`step_3.md:58`). That breaks the round-2 rule that a dataclass field is added in the step that first reads it. CI's vulture run (`--min-confidence 60`) likely flags the unread field on the step 2 commit (analytical, not probed). Add `caption` in step 3, together with `owner` and `key=None`.

**Decisions**:

dismiss

**Changes**:

dismiss
