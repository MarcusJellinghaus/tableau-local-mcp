# review-implementation review log 1

## Round 1 — 2026-12-29

**Findings**:

`src/tableau_local_mcp/tools/worksheets_modify.py:283` — medium — The `add_rows` description says new continuous fields get `+` only "after a continuous last field" and that "others nest (/)". But two new measures added after a dimension are joined to each other: `(D / E)` plus B and C gives `((D / E) / (B + C))`. An LLM reading the text would expect `(D / E / B / C)` and may avoid the one call that builds the wanted shelf. Reword it to match `_build_shelf`, for example "Neighbouring continuous fields, including the shelf's last one, get one axis each (+); others nest (/)". Then update `tests/description_snapshot.json`.
`src/tableau_local_mcp/xml_helpers.py:427` — low — When `current` is given and `table` is None, the `qk` suffix fallback of `_is_continuous` is skipped without notice. A stored `[ds].[sum:A:qk]` then counts as having no axis, although the docstring promises `_is_continuous`. All current callers pass `table`. Make `table` required whenever `current` is given, or call `_is_continuous` with an empty table, so the two arguments can't drift apart.
`src/tableau_local_mcp/xml_helpers.py:428` — low — The modify branch packs several tricks into a few lines: `[None, *_CHAIN_RE.finditer(current)][-1]`, the `n` index, and the `0 in list(accumulate(...))[:-1]` depth test. Pulling the last match and the "needs outer brackets" test into small named helpers (for example `_last_chain` and `_wrapped_whole`) would make it readable without the comment, without changing behaviour.

**Decisions**:

tasks

- Reword the `add_rows` description in src/tableau_local_mcp/tools/worksheets_modify.py (around line 283) to match `_build_shelf`. Neighbouring continuous fields, including the shelf's current last field, each get their own axis (+), and all other fields nest (/). For example: "Neighbouring continuous fields, including the shelf's last one, get one axis each (+); others nest (/)". Then regenerate or update tests/description_snapshot.json to match.
- In src/tableau_local_mcp/xml_helpers.py (around line 427), stop the modify branch from silently skipping the `qk` suffix fallback of `_is_continuous` when `current` is given and `table` is None. Either make `table` required whenever `current` is passed (raise ValueError if it is missing), or call `_is_continuous` with an empty table so the fallback still applies. Add a test where a stored `[ds].[sum:A:qk]` last field counts as continuous on that path.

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
