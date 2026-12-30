# review-implementation review log 1

## Round 1 — 2026-12-30

**Findings**:

`src/tableau_local_mcp/tooltip_refs.py:30` — medium — The bin refusal message always tells the user to create the calculated field `ATTR(FLOOR(<source> / <size>) * <size>)` with datatype integer. `tableau_add_bin` accepts a fractional `bin_size` (e.g. `0.5`), and a `size-parameter` can be a real. In those cases the formula returns a real, so the suggested datatype is wrong. Name datatype `real` when the size isn't a whole number or comes from a parameter. Add a test for a fractional bin size.

**Decisions**:

tasks

- In src/tableau_local_mcp/tooltip_refs.py (around line 30), make the bin refusal message name the calculated field's datatype from the bin: `integer` only when the bin size is a whole number literal, `real` when the size is fractional (e.g. 0.5) or comes from a `size-parameter`. Add tests that check the message for a fractional bin size and for a parameter-driven bin size, and keep the existing whole-number case naming `integer`.

**Changes**:

applied

## Round 2 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
