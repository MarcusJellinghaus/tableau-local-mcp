# review-plan review log 1

## Round 1 — 2026-12-29

**Findings**:

pr_info/steps/step_3.md:53 — medium — When the stored shelf has no outer brackets (`A + B`, or Tableau's crossing form `D * A`) and a field without an axis comes after it, the stored text is nested as a bare term. `A + B` plus dimension E gives `(A + B / E)` instead of `((A + B) / E)`, which breaks the issue's rule that "the rest is nested". Wrap such text in brackets before nesting, and add a DATA/TESTS case `A + B` + C, E → `((A + B + C) / E)` (precedence analytical, not checked in Tableau).
pr_info/steps/step_3.md:79 — medium — Wrong setup: Sheet 1's rows in `BASE_TWB` hold `[none:Region:nk]`. `[none:Order Date:ok]` is on Sheet 2. Name Sheet 2, or the expected values `(OD / …)` won't match.
pr_info/steps/step_2.md:36 — medium — The temporary modify call is about 100 characters at its indent. The formatter wraps it and adds lines to `worksheets_modify.py` (597 lines, CI fails above 600), and the step has no fallback. Build the pairs in the existing `refs = …` line, e.g. `refs = [(str(i["qualified_ref"]), False) for i in infos]` and `[(current, False), *refs]`, or add step 3's shorten-or-`.blocked.txt` rule.
pr_info/steps/step_3.md:34 — low — The new `fields` (`list[tuple[str, bool]]`) reuses the loop variable `fields` (`list[str]`) from the resolve loop in `tableau_modify_worksheet`. Strict mypy rejects the redefinition, so pick another name.
pr_info/steps/step_3.md:86 — low — "add_cols on an empty shelf": both sheets' cols hold `[sum:Amount:qk]`, so the test needs `clear_cols=True` or another empty shelf; say which.
pr_info/steps/step_2.md:58 — low — `tests/test_build_shelf.py` doesn't mirror the source layout. `_build_shelf` lives in `xml_helpers.py`, and `tests/test_xml_helpers.py` already exists, so put the unit tests there (also in step_3.md:68).
pr_info/steps/step_1.md:45 — low — After the move, `test_is_continuous` tests an `xml_helpers` function but stays in `tests/test_palette_xml.py`. Under the refactoring rule "map each test to the module it calls", move it to `tests/test_xml_helpers.py`.

**Decisions**:

tasks

- pr_info/steps/step_3.md:53 — When the stored shelf text has no outer brackets (e.g. `A + B` or the crossing form `D * A`) and a field without an axis follows, require wrapping the stored text in brackets before nesting, so `A + B` plus dimension E gives `((A + B) / E)`. Add a DATA/TESTS case: `A + B` + C, E → `((A + B + C) / E)`, and mark the precedence as analytical, not checked in Tableau.
- pr_info/steps/step_3.md:79 — Fix the test setup: `[none:Order Date:ok]` is on Sheet 2's rows in `BASE_TWB`, not Sheet 1's (Sheet 1 holds `[none:Region:nk]`). Name Sheet 2 so the expected `(OD / …)` values match.
- pr_info/steps/step_2.md:36 — Keep the temporary modify call short so the formatter doesn't push `worksheets_modify.py` over 600 lines. Build the pairs in the existing `refs = …` line, e.g. `refs = [(str(i["qualified_ref"]), False) for i in infos]` and `[(current, False), *refs]`. Also add step 3's shorten-or-`.blocked.txt` fallback rule to this step.
- pr_info/steps/step_3.md:34 — Rename the new `list[tuple[str, bool]]` variable so it doesn't redefine the resolve loop's `fields` (`list[str]`) in `tableau_modify_worksheet`, which strict mypy rejects.
- pr_info/steps/step_3.md:86 — Say how the 'add_cols on an empty shelf' test gets an empty cols shelf. Both sheets hold `[sum:Amount:qk]`, so specify `clear_cols=True` or name a different empty shelf.
- pr_info/steps/step_2.md:58 and pr_info/steps/step_3.md:68 — Put the `_build_shelf` unit tests in the existing `tests/test_xml_helpers.py` instead of a new `tests/test_build_shelf.py`.
- pr_info/steps/step_1.md:45 — After moving `is_continuous` to `xml_helpers`, also move `test_is_continuous` from `tests/test_palette_xml.py` to `tests/test_xml_helpers.py`.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied
