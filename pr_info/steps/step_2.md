# Step 2: `formula_fields.py` — known fields, matching, `_resolve_formula`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (sections "Which fields are known",
> "Matching", "Constraints"). Implement step 2 as described in `pr_info/steps/step_2.md`:
> tests first, then the code. No tool changes yet. One commit.

## WHERE

- New: `src/tableau_local_mcp/formula_fields.py`
- New: `tests/test_formula_fields.py`
- Modify: `.importlinter`, `docs/architecture/architecture.md`

## WHAT

```python
@dataclass(frozen=True)
class _Field:
    name: str             # stored internal name, bracketed: "[Amount]", "[a].[b]"
    caption: str          # caption, or _unbracket(name) when there is none
    elem: etree._Element  # column, group, or metadata-record

def _known_fields(ds: etree._Element) -> list[_Field]: ...
def _has_physical_fields(ds: etree._Element) -> bool: ...
def _match(fields: list[_Field], ref: str) -> list[_Field]: ...
def _resolve_formula(root: etree._Element, ds: etree._Element, formula: str) -> tuple[str, list[str]]:
    """Return the formula with every reference written by internal name, plus warnings."""
```

Private helpers as needed, e.g. `_resolve_ref(root, ds, ref) -> str | None` (None = unknown
and allowed, see the warning case) and `_ref_datasource(root, part) -> etree._Element`.

## HOW

- Imports: `_field_candidates`, `_field_column`, `_own_columns` from `xml_helpers`;
  `_split_formula`, `_chain_names`, `_is_name_chain`, `_escape_name`, `_unbracket` from
  `formula_text`;
  `difflib` for similar names.
- Reads `<group>` children directly (it can't import `set_xml`).
- Doesn't use `_find_column_in_ds` or `_resolve_field_full`.
- `.importlinter`: add `formula_fields` to the line
  `workbook_io | dashboard_xml | action_xml | worksheet_xml | set_xml | field_columns`.
- `docs/architecture/architecture.md`: a bullet for `formula_fields.py`; import rule
  `formula_fields` → `xml_helpers`, `formula_text`.

## ALGORITHM

```
_known_fields: for col in _field_candidates(ds): name = col name if role else _field_column(col) name
               + every <group> child of ds, + every <local-name> text (elem = its metadata-record)
               keep the first per name (dict); caption = caption attr or _unbracket(name)
_match(ref):   text = _unbracket(ref); levels: caption==text, name==ref, lower(caption)==lower(text),
               lower(name)==lower(ref); first level with hits wins; on level 1 with several hits
               keep the one with name==ref if exactly one
_resolve_ref:  hits = _match(known(ds), ref)                      # whole chain first
               none and len(_chain_names(ref)) > 1: other = _ref_datasource(root, first part);
                   hits = _match(known(other), rest of chain); prefix "[other]." unless other is ds
               one hit: refuse it if not _is_name_chain(hit.name); return prefix + hit.name
               several: error listing their internal names; none: unknown-field error (below)
_resolve_formula: map _resolve_ref over the "ref" pieces of _split_formula; join
```

Unknown-field error, in this order of hints:

- the name is a field of the `Parameters` datasource → suggest `[Parameters].[<caption>]`
- the name is `Number of Records` (any case) → suggest `COUNT([<caption>])` for each table
  object (`datatype='table'`)
- otherwise: similar captions (`difflib.get_close_matches`)
- the name contains `[` → add the `]]` hint from step 1

`_has_physical_fields`: some own column without a role, a `<local-name>`, or a direct column
without calculation whose datatype isn't `table`. It is checked on the datasource searched for
the reference: for a reference to another datasource such as `[Published].[X]`, that is the
named datasource, not the local `ds`. When it is False, an unknown reference stays as written
and `_resolve_formula` returns one warning naming those references.

The `Parameters` datasource is excluded from this rule: parameter columns always hold a
`<calculation>`, so it would otherwise count as having no physical fields. An unknown
parameter reference such as `[Parameters].[Nope]` always raises the unknown-field error and is
never written with a warning.

## DATA

- `_resolve_formula(root, ds, "[Amount incl. VAT] > 1000")` →
  `("[Calculation_Amount_incl__VAT] > 1000", [])`
- `[Parameters].[Rate]` → `[Parameters].[Parameter 1]`; `[demo].[Amount]` in demo → `[Amount]`;
  `[Targets].[Goal]` from Sales → `[federated.targets].[Calculation_2]`
- Errors (`ToolFailure`), e.g.
  `Unknown field [Revenue] in datasource 'Sales'. Similar fields: …`,
  `[C1] matches several fields: [Calculation_1], [Calculation_2]. Use the internal name.`,
  `Unknown datasource [nope] in [nope].[Amount].`,
  `[Rate] is a parameter: write [Parameters].[Rate].`,
  `Field 'Top [x]' is stored as [Top [x]], which has unmatched brackets; it can't be used in a formula.`

## TESTS

- `tests/test_formula_fields.py` (new), on small hand-written workbooks (strings in the test):
  - caption → internal name; internal name kept; case-insensitive levels; caption and internal
    name that differ only in case
  - a set and a calculated field with caption `C1`: both reachable; a raw field and a table
    calculation `Amount`: both reachable; real ambiguity is an error listing internal names
  - a raw column twice (connection and object graph) plus a `<local-name>` is one field
  - copies in `<datasource-dependencies>` are not own fields
  - a caption containing `]`; the table object's two-part name and its caption
  - `[Other].[Field]` by internal name and by unique caption; own datasource left out; unknown
    datasource; `[Parameters].[…]`; a bare parameter name
  - an unknown parameter `[Parameters].[Nope]`: an error that names it and lists similar
    parameters (never kept with a warning)
  - unknown field with similar names; `[Number of Records]` hint; `[Size [cm]] + [Amount]` hint
  - a set stored as `[Top [x]]` is refused
  - a datasource without physical fields: unknown kept, one warning; known still rewritten
  - a cross-datasource reference `[Published].[X]` whose target datasource lists no physical
    fields (the local `ds` has some): the formula is written with the reference kept, and one
    warning is added
  - text in strings and comments unchanged; line breaks kept
- Slow / integration tests: none.
