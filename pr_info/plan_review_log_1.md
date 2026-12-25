# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_2.md:86 — high — `test_query_hyper_sees_size_change_with_same_mtime` relies on a 10-row and a 50-row `.hyper` giving archives of different sizes. The archives are uncompressed (`ZIP_STORED`), and Hyper allocates file space in fixed blocks, so both files can easily be the same size. The test would then fail even with correct code. Fix: guarantee the size change (e.g. add an extra entry to `new.twbx`) and assert that the sizes differ before querying.
pr_info/steps/step_4.md:104 — medium — The `..` case uses `"sub/../sales.twb"` for all three tools. `tableau_query_hyper`'s validator accepts only `.hyper`/`.twbx`, so building its input raises a pydantic `ValidationError` instead of returning the refusal text. Name a per-tool extension (e.g. `sub/../credit.hyper`), as the link case already does with `link.hyper`.
pr_info/steps/step_4.md:108 — medium — The outside-`output_path` save test uses a target that doesn't exist, so "no `.bak` exists" passes whether or not the check runs before the backup (`_make_backup` skips missing files). The issue requires `output_path` to be checked before the backup. Use an existing outside file and assert it is unchanged and has no `.bak` next to it.
pr_info/steps/summary.md:100 — low — Steps 1–3 leave the declared `mcp-coder-utils` dependency unimported, so the `deptry src` check in CI reports it as unused (DEP002) until step 4. Say that this is expected for those commits, or the "checks green after every step" rule is broken without comment.
pr_info/steps/step_5.md:24 — low — The XML parser change (`resolve_entities=False, no_network=True`) has no matching TESTS item. A one-case test (a workbook with an internal entity is not expanded) would cover it.

**Decisions**:

tasks

- pr_info/steps/step_2.md:86 — make `test_query_hyper_sees_size_change_with_same_mtime` force the size change, e.g. by adding an extra entry to `new.twbx`. Before querying, assert that the old and new archive sizes differ, so the test cannot fail just because Hyper's block allocation gives both files the same size.
- pr_info/steps/step_4.md:104 — in the `..` traversal case, give each tool an input that passes its own extension validation, e.g. `sub/../credit.hyper` for `tableau_query_hyper`, the way the link case already uses `link.hyper`. The test then sees the refusal text instead of a pydantic `ValidationError`.
- pr_info/steps/step_4.md:108 — change the outside-`output_path` save test to target an existing file outside the project. Assert that the file's content is unchanged and that no `.bak` file exists next to it. This proves `output_path` is checked before the backup is made.
- pr_info/steps/summary.md:100 / step plan — keep `deptry src` green after every step. Move the `mcp-coder-utils` dependency declaration into step 4, the first step that imports it. If it must stay in step 1, add a deptry DEP002 ignore for it and remove that ignore in step 4.
- pr_info/steps/step_5.md:24 — add a TESTS item for the parser change (`resolve_entities=False, no_network=True`): load a workbook that defines an internal entity and assert the entity is not expanded.

**Changes**:

applied
applied
applied
applied
applied
applied
