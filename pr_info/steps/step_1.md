# Step 1 — Text parser for chains and `prefix:name:suffix`

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 and this file. Implement step 1 only:
> write the tests first, then the two functions in `formula_text.py`, then update
> `docs/architecture/architecture.md`. Text only: `formula_text.py` imports nothing
> from the package. One commit.

## WHERE

- `src/tableau_local_mcp/formula_text.py`
- `tests/test_formula_qualifiers.py` (new)
- `docs/architecture/architecture.md`: the `formula_text.py` bullet

## WHAT

```python
@dataclass(frozen=True)
class _Qualifier:
    """One reading of prefix:name:suffix."""
    prefixes: tuple[str, ...]  # outermost first: ("pcto", "sum")
    name: str                  # plain text, or a bracketed chain for a chain input
    suffix: str                # "qk", "nk", "ok"
    number: str                # ":2" or ""

def _split_chain(text: str) -> tuple[str, str] | None: ...
def _qualifier_readings(text: str) -> list[_Qualifier]: ...
```

## ALGORITHM

`_split_chain`:
```
if not _is_name_chain(text): return None
names = _chain_names(text)
return (names[0], ".".join(names[1:])) if len(names) >= 2 else None
```

`_qualifier_readings`:
```
names = _chain_names(text) if _is_name_chain(text) else []
head, body = (names[:-1], _unbracket(names[-1])) if names else ([], text)   # a one-name chain loses its brackets too
number = trailing ":<digits>" of body, cut off body
first, last = body.find(":"), body.rfind(":");  no reading when first == last
prefixes, name, suffix = (body[:first],), body[first+1:last], body[last+1:]
yield each reading, then while ":" in name: move the part before the first ":" into prefixes
(skip readings with an empty prefix, name or suffix; for a chain, name = head + [_escape_name(name)] joined by ".")
```

## DATA

- `_split_chain("[ds].[Size [cm]]]")` → `("[ds]", "[Size [cm]]]")`; `_split_chain("[Amount]")` → `None`;
  `_split_chain("[Top [x]]")` → `None`.
- `_qualifier_readings("pcto:sum:Amount:qk:2")` →
  `[_Qualifier(("pcto",), "sum:Amount", "qk", ":2"), _Qualifier(("pcto", "sum"), "Amount", "qk", ":2")]`.
- `_qualifier_readings("[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]")` →
  `[_Qualifier(("cnt",), "[__tableau_internal_object_id__].[demo.csv_X]", "qk", "")]`.
- `_qualifier_readings("[sum:Amount:qk]")` → `[_Qualifier(("sum",), "Amount", "qk", "")]`, the
  same as for `sum:Amount:qk`; `_qualifier_readings("[sum:Size [cm]]:qk]")` →
  `[_Qualifier(("sum",), "Size [cm]", "qk", "")]`. The name of a one-name input is plain
  text; only a chain input gives a bracketed chain.
- `_qualifier_readings(":Measure Names")`, `_qualifier_readings("[:Measure Names]")` and
  `_qualifier_readings("Amount")` → `[]`.

## TESTS

`tests/test_formula_qualifiers.py` (parametrized):
- `_split_chain`: two and three names, a name with `]]`, `.` and `:` inside a name
  (`[ds].[Ratio: A.B]`), a single name, unmatched brackets, plain text.
- `_qualifier_readings`:
  - `sum:Amount:qk`;
  - a name with colons (`sum:Ratio: A:qk` → name `Ratio: A` first);
  - `pcto:sum:Amount:qk` with and without `:2`;
  - `sum:Size [cm]:qk`;
  - the bracketed one-name inputs `[sum:Amount:qk]` (prefix `sum`, name `Amount`, suffix
    `qk`) and `[sum:Size [cm]]:qk]` (name `Size [cm]`);
  - the object-id chain;
  - `:Measure Names`, `Amount` and `a:b` (no reading).

Slow or integration tests: none.
