# Step 1: `reply_stop.py`, the shared stopping point

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`). Implement
> step 1 only: write the tests first, then the module, then update `.importlinter` and
> `docs/architecture/architecture.md`. No tool changes yet. Finish with all checks passing
> and one commit.

## WHERE

- New: `src/tableau_local_mcp/reply_stop.py`
- New: `tests/test_reply_stop.py`
- Modified: `.importlinter`: add `reply_stop` to the layer
  `app | state | xml_helpers | value_keys | xml_order | models_common | twb_writer | datasource_info | sheet_refs`
- Modified: `docs/architecture/architecture.md`: one bullet for `reply_stop.py` in the list
  of core modules (what it holds, the two constants and why they sit below #89's limits)

## WHAT

```python
STOP_CHARS = 20_000   # closing line included; below #89's 24,000
STOP_LINES = 900      # closing line included; below #89's 1,000
LINE_CHARS = 1_000    # wrap width of name and value lists; below #89's 4,000 per line

def _quoted(name: str) -> str: ...
def _matches(needle: str, *names: str) -> bool: ...
def _wrap(label: str, items: Sequence[str], count: int | None = None) -> list[str]: ...
def _stop_line(shown: int, total: int, hint: str = "") -> str: ...
def _fit(
    entries: Sequence[str], *, head: str = "", sep: str = "\n", hint: str = ""
) -> str: ...
def _fit_groups(
    groups: Sequence[tuple[str, Sequence[str]]], *, head: str = "", hint: str = ""
) -> str: ...
```

## HOW

- The module imports nothing from the package: only `collections.abc.Sequence`.
- Later steps call `_fit` / `_fit_groups` at the end of a tool, on entries that are
  already formatted.

## ALGORITHM

`_fit`:
```
used = size of head (chars, lines); reserve room for the closing line
kept = []
for entry in entries:
    if kept and used + entry + sep + reserve > STOP_CHARS / STOP_LINES: break
    kept.append(entry); used += entry + sep
return head, then sep.join(kept), then _stop_line(len(kept), len(entries), hint) only if something was left out
```

`_fit_groups`:
```
lines = all _wrap(label, items) in the given order
if head + lines fit: return them
order groups by len(items), smallest first; total = sum of all items
add names one by one (name + ", " counted) while they fit; the first name always fits
show each started group with _wrap(label, shown_names, count=len(items))
stop after the first group that was cut; append _stop_line(shown, total, hint)
```

## DATA

- `_quoted("Sales, net")` → `'"Sales, net"'`; a name without a comma stays as it is.
- `_matches("sales", "Sales Band", "[Calc_1]")` → True. Brackets are removed from the
  needle and the names, and the match is a case-insensitive substring.
- `_wrap("measures, real", ["A", "B"], count=201)` → `["measures, real (201): A, B"]`.
  Lines longer than `LINE_CHARS` go on with a continuation line indented two spaces. Every
  item is passed through `_quoted`.
- `_stop_line(60, 243, "name")` → `"60 of 243 shown, filter by name"`;
  `_stop_line(5, 9)` → `"5 of 9 shown"`.
- `_fit` / `_fit_groups` return one string, with no trailing newline.

## TESTS

`tests/test_reply_stop.py`:
- entries below the stopping point: everything is joined, and there is no closing line;
- entries above `STOP_CHARS`: the reply ends after a complete entry, the closing line
  says `N of M shown, filter by name`, and the length is at most `STOP_CHARS`;
- many short entries above `STOP_LINES`: at most `STOP_LINES` lines, closing line
  included;
- without a hint: only `N of M shown`;
- a single entry longer than `STOP_CHARS` is returned whole;
- `_fit_groups` below the limit keeps the given order. Above it, the smallest group comes
  first, the cut falls after a complete name, the group's header shows its full count,
  and the closing line counts names;
- `_wrap`: every line is at most `LINE_CHARS` (plus one name), and a name with a comma is
  quoted;
- `_matches`: substring, case, brackets, and a neighbour ("Sales" finds "Sales Band").

Slow or integration tests: none.
