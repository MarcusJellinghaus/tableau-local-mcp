# Summary: resolve formula references, unique internal names (#97)

## Goal

`tableau_add_calculated_field` and `tableau_add_table_calculation` write a formula only after
every `[reference]` in it is resolved to an existing field and written with that field's
internal name. New fields get a unique internal name, and one shared check refuses a display
name that is already used. `tableau_list_calculated_fields` shows formulas with captions, so
its output works as input again.

Issue #97 holds the full rules (matching order, errors, constraints, tests). This plan doesn't
repeat them; read the issue before each step.

## Architectural / design changes

Two new core modules, both reused later by #100, #106, #108 and #116:

| Module | Layer | Content |
|---|---|---|
| `formula_text.py` | new lowest layer, below `xml_helpers`; imports nothing from the package | Text only: one regex splits a formula into code, strings, comments and reference chains; errors for unclosed brackets, quotes and comments; `_escape_name`, `_chain_names`, and `_unbracket` (moved from `xml_helpers`) |
| `formula_fields.py` | beside `set_xml` (above `xml_helpers`) | The fields a formula may use (`_known_fields`), the four-level matcher, `_resolve_formula`, `_shown_formula`, the unique internal name, the shared new-name check and `_prepare_new_field`; `_sanitize_field_name` (moved from `tools/calc_fields.py`) |

Design choices for simplicity (KISS):

- **One regex, no hand-written parser.** Strings, comments, reference chains and a last
  "bad" alternative (`'`, `"`, `[`, `]`, `/*` that start nothing valid) are found in one
  `re.finditer` pass. Names use a possessive quantifier (Python 3.11+), so
  `[Size [cm]]` is an unclosed bracket and `[Size [cm]] + [Amount]` reads as one name
  `Size [cm] + [Amount`, exactly as the issue describes. Rewriting a formula is joining the
  pieces again, so line breaks and all text outside references stay untouched.
- **Match on the bracketed text.** An internal name is matched by comparing the reference as
  written (`[Amount]`, `[__tableau_internal_object_id__].[demo.csv_…]`) with the stored name;
  a caption is matched against `_unbracket(reference)`. So "try the whole chain first" and
  "write the stored name unchanged" need no extra code, and no name is ever rebuilt.
- **A field is one small record** `_Field(name, caption, elem)`; duplicates are removed by
  stored name. A raw connection column's stored name comes from `_field_column`.
- **One entry point for both add tools.** `_prepare_new_field` runs the name check, resolves
  the formula and picks the unique internal name; the tools only insert the column.
- **The list tool reuses the matcher:** a reference shows its caption when resolving that
  caption returns the same field.
- **Settled details:**
  - Addressing of `tableau_add_table_calculation` keeps `_find_column_in_ds` and writes the
    found column's stored name unchanged (no `strip("[]")`).
  - A datasource in a reference is found by exact internal name, or by a caption that matches
    exactly one datasource.
  - A datasource without physical fields: resolvable references are rewritten, unknown ones
    stay as written, and the reply carries one warning.
  - Tool descriptions and input models stay unchanged, so `tests/tool_snapshot.json` doesn't
    change.

Import rules after the change: `xml_helpers` → `formula_text`; `formula_fields` →
`xml_helpers` and `formula_text`; tools may import both. `.importlinter` is `exhaustive`, so
both modules get their layer there, and each gets a line in `docs/architecture/architecture.md`.

## Files

Created:

- `src/tableau_local_mcp/formula_text.py`
- `src/tableau_local_mcp/formula_fields.py`
- `tests/test_formula_text.py`
- `tests/test_formula_fields.py`
- `tests/tools/test_calc_field_formulas.py`
- `tests/tools/test_table_calc_formulas.py`

Modified:

- `src/tableau_local_mcp/xml_helpers.py` (`_unbracket` moves out; `_field_column` uses `_escape_name`)
- `src/tableau_local_mcp/tools/workbook.py` (imports `_unbracket` from `formula_text`)
- `src/tableau_local_mcp/tools/calc_fields.py` (add and list tools; `_sanitize_field_name` moves out)
- `src/tableau_local_mcp/tools/field_organization.py` (table calculation tool)
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/test_xml_helpers.py` (`test_unbracket` moves to `tests/test_formula_text.py`)
- `tests/tools/test_field_organization_failures.py` (new duplicate-name text)
- Existing tests whose formulas point to fields that don't exist, if the full run finds any

## Steps

1. `formula_text.py`: split formulas, escape names, move `_unbracket`.
2. `formula_fields.py`: known fields, matching, `_resolve_formula`.
3. `formula_fields.py`: new names (unique internal name, name check, `_prepare_new_field`).
4. `tableau_add_calculated_field` uses `_prepare_new_field`.
5. `tableau_add_table_calculation` uses `_prepare_new_field`; addressing writes stored names.
6. `tableau_list_calculated_fields` shows formulas with captions (`_shown_formula`).
