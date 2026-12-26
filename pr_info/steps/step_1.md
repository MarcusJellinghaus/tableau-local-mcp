# Step 1: `formula_text.py` — split formulas, escape names, move `_unbracket`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (sections "Formula text", "Shared code",
> "Constraints"). Implement step 1 as described in `pr_info/steps/step_1.md`: write the tests
> first, then the module, then move `_unbracket`. One commit.

## WHERE

- New: `src/tableau_local_mcp/formula_text.py`
- New: `tests/test_formula_text.py`
- Modify: `src/tableau_local_mcp/xml_helpers.py`, `src/tableau_local_mcp/tools/workbook.py`,
  `tests/test_xml_helpers.py`, `.importlinter`, `docs/architecture/architecture.md`

## WHAT

```python
def _split_formula(formula: str) -> list[tuple[str, str]]:
    """Cut a formula into (kind, text) pieces; kind is "code", "string", "comment" or "ref".

    "".join(text for _, text in pieces) == formula.
    Raises ToolFailure for an unclosed bracket, quote or comment, or a ] without [.
    """

def _chain_names(ref: str) -> list[str]:
    """The bracketed names of a reference chain: "[a].[b]" -> ["[a]", "[b]"]."""

def _is_name_chain(text: str) -> bool:
    """True when text is one valid reference chain (CHAIN.fullmatch); "[Top [x]]" is not."""

def _escape_name(name: str) -> str:
    """"Size [cm]" -> "[Size [cm]]]": brackets around, every ] doubled."""

def _unbracket(name: str) -> str:  # moved unchanged from xml_helpers
```

## HOW

- The module imports only `re` and `ToolFailure` (`mcp_coder_utils`), nothing from the package.
- `xml_helpers.py`: delete `_unbracket`, import `_unbracket` and `_escape_name` from
  `formula_text`; `_field_column` builds its name with `_escape_name(raw.get("name", ""))`.
- `tools/workbook.py`: import `_unbracket` from `formula_text` instead of `xml_helpers`.
- `tests/test_xml_helpers.py`: remove `test_unbracket` and the `_unbracket` import; the test
  moves into `tests/test_formula_text.py`.
- `.importlinter`: add a new last layer line `formula_text` below
  `app | state | xml_helpers | …`.
- `docs/architecture/architecture.md`: a bullet for `formula_text.py`; remove `_unbracket`
  from the `xml_helpers` bullet; add `xml_helpers` → `formula_text` to the import rules.

## ALGORITHM

```
NAME  = r"\[(?:[^\]]|\]\])*+\]"            # possessive: no backtracking into "]]"
CHAIN = rf"{NAME}(?:\.{NAME})*+"
TOKEN = string ('…' with '' | "…" with "") | comment (//… to line end | /*…*/, DOTALL)
        | ref (CHAIN) | bad (' " [ ] or /*)
for m in TOKEN.finditer(formula): text between matches -> ("code", …); m -> its kind
bad match -> ToolFailure naming kind and 1-based position; bracket errors add the hint
             "A ] inside a name is written ]], e.g. [Size [cm]]]."
```

## DATA

- `_split_formula("SUM([Amount]) // x\n+ 'a''b'")` →
  `[("code","SUM("), ("ref","[Amount]"), ("code",") "), ("comment","// x"), ("code","\n+ "), ("string","'a''b'")]`
- Error texts, e.g. `Unclosed bracket at position 5 of the formula. A ] inside a name is written ]], e.g. [Size [cm]]].`,
  `Unclosed quote at position 3 of the formula.`, `Unclosed comment at position 1 of the formula.`,
  `Bracket ] without [ at position 9 of the formula. A ] inside …`.

## TESTS

- `tests/test_formula_text.py` (new):
  - round trip: joining the pieces gives the formula back, with `\n` and `\r\n` kept
  - strings with doubled quotes in both quote kinds; `[x]` inside a string or a comment is not a ref
  - `//` comment ends at the line break; `/* */` over several lines
  - chains: `[ds].[Amount]`, `[__tableau_internal_object_id__].[demo.csv_X]`, a name with `.` (`[A.B]`)
  - `]]` in a name: `[Size [cm]]]` is one ref
  - errors: `SUM([Amount`, `[Size [cm]]` (unclosed bracket, with hint), `'abc`, `"abc`, `/* x`, `a ] b`
  - `[Size [cm]] + [Amount]` is one ref `[Size [cm]] + [Amount]` (the unknown-name hint follows in step 2)
  - `_chain_names`, `_is_name_chain` (`[Top [x]]` is False), `_escape_name`, and the moved
    `test_unbracket` cases
- `tests/test_xml_helpers.py`: `test_unbracket` removed; `_field_column` tests stay green.
- Slow / integration tests: none.
