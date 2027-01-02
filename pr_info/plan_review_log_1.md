# review-plan review log 1

## Round 1 — 2027-01-02

**Findings**:

pr_info/steps/step_3.md:27 — medium — `cols` → `columns` omits `annotation_xml.py` (`_add_corners(..., cols)` at src line 299, the Columns shelf position), so an old word the issue names stays in the code.
pr_info/steps/step_3.md:32 — medium — The maps rename `params` → `parameters` only in `describe/`; locals named `params` that hold parameters or the Parameters data source remain in `formula_fields.py:163`, `field_uses.py:464`, `tools/field_organization.py:319`, `tools/field_properties.py:84` and `:313`, and `tools/describe_workbook.py:309`.
pr_info/steps/step_3.md:50 — low — The docstring list omits the old tool word "encodings"/"encoding shelf" in `tools/mark_properties.py` (today's `encodings.py` lines 1, 145, 329), which the issue and `summary.md` say should take today's words.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 27), extend the `cols` → `columns` rename to include `annotation_xml.py`, where `_add_corners(..., cols)` takes the Columns shelf position.
- In pr_info/steps/step_3.md (around line 32), extend the `params` → `parameters` rename beyond `describe/` to the locals that hold parameters or the Parameters data source: `formula_fields.py:163`, `field_uses.py:464`, `tools/field_organization.py:319`, `tools/field_properties.py:84` and `:313`, and `tools/describe_workbook.py:309`.
- In pr_info/steps/step_3.md (around line 50), add to the docstring list the old words "encodings"/"encoding shelf" in `tools/mark_properties.py` (lines 1, 145 and 329 of today's `encodings.py`), replacing them with the tools' current words.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2027-01-02

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
