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

## Round 2 — 2026-12-29

**Findings**:

pr_info/steps/step_3.md:80 — high — `tests/test_xml_helpers.py` is already at 535 lines. Step 1 moves `test_is_continuous` and a table fixture into it (about 30 lines). Step 2 (step_2.md:62) adds about 12 parametrized `_build_shelf` cases, and step 3 adds about 17 `current` cases plus the dependencies test. Their long `[ds].[…:qk]` refs get wrapped by the formatter, so the file goes well past the 600-line CI limit, and neither step has a fallback. Put the `_build_shelf` unit tests in their own file (e.g. `tests/test_xml_helpers_shelf.py`), or add the shorten-or-`.blocked.txt` size rule for this file to steps 1–3.
pr_info/steps/step_1.md:46 — medium — `test_is_continuous` can't move "unchanged apart from the import path". It calls the file-local `_workbook()`, `_table()` and `_DEPS` in `tests/test_palette_xml.py`, and the other palette tests still use them. The step should say the moved test builds its own minimal `<table><view>` with the `_DEPS` columns it needs (Product, Multiple Values, Latitude (generated), yr:Order Date) in `tests/test_xml_helpers.py`.

**Decisions**:

tasks

- pr_info/steps/step_2.md:62 and pr_info/steps/step_3.md:80 — Put all `_build_shelf` unit tests, both step 2's parametrized cases and step 3's `current` cases and dependencies test, in a new file `tests/test_xml_helpers_shelf.py` instead of `tests/test_xml_helpers.py`. Otherwise the formatter's wrapped refs push that file (535 lines today) past the 600-line CI limit. Make sure step 1's move of `test_is_continuous` and its fixture still leaves `tests/test_xml_helpers.py` under 600 lines. If it might not, add the shorten-or-`.blocked.txt` fallback rule to step 1.
- pr_info/steps/step_1.md:46 — Drop the claim that `test_is_continuous` moves 'unchanged apart from the import path'. It depends on `_workbook()`, `_table()` and `_DEPS`, which are local to `tests/test_palette_xml.py` and still used by the palette tests there. State that the moved test builds its own minimal `<table><view>` fixture in its new file, holding only the `_DEPS` columns it needs: Product, Multiple Values, Latitude (generated), yr:Order Date.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-29

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
