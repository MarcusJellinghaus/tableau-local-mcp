# Step 3 — `tableau_add_encoding` replaces the field's `none:` on Tooltip and in the text

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) only.
Steps 1–2 are done. Write the tests first, then the code. One commit: tests,
implementation, checks passing.

## WHERE

- `src/tableau_local_mcp/tooltip_refs.py` — three helpers
- `src/tableau_local_mcp/tools/encodings.py` — the Tooltip branch of `tableau_add_encoding`
- `docs/architecture/architecture.md` — extend the `tooltip_refs.py` bullet
- Tests: `tests/tools/test_tooltip_dimensions.py`, `tests/reply_snapshot.json` if a reply
  case is added

## WHAT

```python
def _replaces_none(info: dict[str, Any]) -> bool
    # _is_dimension(info) and info["base_prefix"] in _AGGREGATED

def _none_refs(info: dict[str, Any]) -> list[str]
    # [ds].[none:<name>:nk], [ds].[none:<name>:ok], [ds].[none:<name>:qk]
    # ds part = qualified_ref without qualified_name; name = _unbracket(column name), escaped

def _on_other_shelf(table: etree._Element, ref: str) -> bool
    # ref in the text of table/rows, table/cols, table/pages (and its descendants),
    # or the column of any panes/pane/encodings/* except <tooltip>

def _swap_placeholder(table: etree._Element, old: str, new: str) -> bool
    # in every panes/pane/customized-tooltip//run whose text doesn't start with "<Sheet":
    # replace f"<{old}>" by f"<{new}>"; True when a run changed
```

## HOW

In `tableau_add_encoding`, the `tag in _REPEATABLE` branch gets a Tooltip case before the
existing "already there" test, used only when `tag == "tooltip" and _replaces_none(info)`.
Everything else (other shelves, `none:` written because aggregation is off, measures,
sets, groups, date parts) keeps today's code path.

## ALGORITHM

```
olds = _none_refs(info)
removed = [e for e in ws.iterfind(".//pane/encodings/tooltip") if e.get("column") in olds]
for e in removed: e.getparent().remove(e)
swapped = [old for old in olds if not _on_other_shelf(table, old) and _swap_placeholder(table, old, ref)]
present = any(e.get("column") == ref for e in encodings.findall("tooltip"))   # first pane
if present and not removed and not swapped: return "No change: ..." (today's text)
if not present: add <tooltip column=ref> ; verb = "Replaced" if removed or swapped else "Added"
```

Use list comprehensions, not `any()`, so every form is handled. Dependencies are added as
today; the unused `none:` column instance stays.

## DATA

Reply as today: `Replaced tooltip attr:Region:nk on 'Sheet 2'.` / `Added ...` / `No change: ...`,
followed by the notes of step 2.

## TESTS

`tests/tools/test_tooltip_dimensions.py` (exact references, prepared sheets via string
replacement of `BASE_TWB`):
- Region already on Tooltip as `none:Region:nk` → it is gone, `attr:Region:nk` once, reply
  `Replaced`.
- `none:` in two panes → removed in both; `attr:` added once, in the first pane.
- Order Date with both `none:Order Date:ok` and `none:Order Date:qk` on Tooltip → both removed.
- `attr:Region:nk` already there beside a leftover `none:Region:nk` → leftover removed,
  no second `attr:`, reply `Replaced`.
- `attr:` already there, nothing else → `No change`.
- Custom text with `<[federated.sales].[none:Region:nk]>` on a sheet where Region is on no
  other shelf → text becomes `<[federated.sales].[attr:Region:nk]>`; also when `attr:` was
  already on Tooltip (text repaired, reply `Replaced`).
- Same with Region on Rows (Sheet 1) → placeholder kept as `none:`; Tooltip still repaired.
- Region on Color only counts as another shelf; a filter on Region alone doesn't.
- A run `<Sheet name="X" filter="<[federated.sales].[none:Region:nk]>">` is unchanged.
- Call order: `tableau_set_tooltip` with `<Region>` first, then `tableau_add_encoding` → text
  holds `attr:`.
- `min` written for Region → also replaces `none:`.
- Aggregation off → `none:Region:nk` added as today; nothing removed, text unchanged.

Slow / integration tests: none.
