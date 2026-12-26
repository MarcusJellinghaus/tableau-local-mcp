# Step 3: `replies.py`; rename and remove of worksheets and dashboards; architecture docs

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 3 only: create
`src/tableau_local_mcp/replies.py`, move `_count` and the reply helper there from `sheet_refs.py`,
and switch the four rename and remove tools to it, without the save reminder. Update the
architecture doc. One commit.

## WHERE

- `src/tableau_local_mcp/replies.py` (new)
- `src/tableau_local_mcp/sheet_refs.py`: `_count` and `_reply` leave; module docstring updated
- `.importlinter`: `replies` added to the layer of `sheet_refs`
- `src/tableau_local_mcp/tools/worksheets_manage.py`: `tableau_rename_worksheet`, `tableau_remove_worksheet`
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_rename_dashboard`, `tableau_remove_dashboard`
- `tests/test_replies.py` (new), `tests/test_sheet_refs.py` (reply tests leave)
- `tests/schema_cases/reply_cases_sheets.py` (new), registered in `test_reply_snapshot.py`
- `docs/architecture/architecture.md`
- Tests asserting `Not saved yet`: `tests/tools/test_dashboards.py`, `tests/tools/test_sheet_thumbnails.py`,
  and any other test asserting these four tools' replies

## WHAT

```python
def _count(n: int, noun: str) -> str:
    """"" for 0, "1 <noun>", "<n> <noun>s"."""                         # unchanged

def _also(label: str, items: list[str]) -> str:
    """"Also <label>: a, b." from the non-empty items; "" without any."""

def _reply(head: str, *notes: str) -> str:
    """The reply of a changing tool: head and non-empty notes, joined with one space."""
```

`_mark_note` joins this module in step 6, together with its first caller.

## HOW

- `tools/worksheets_manage.py` and `tools/dashboards.py` import from `tableau_local_mcp.replies`
  and stop importing `_count` / `_reply` from `sheet_refs`.
- Today: `_reply(head, "updated", items)`. New: `_reply(f"{head}.", _also("updated", items))`,
  and the same for "removed". The text stays as today without " Not saved yet.".
- A rename to the same name returns without storing today ("Renamed worksheet 'A' → 'A'"). New:
  `No change: worksheet 'A' already has this name.`, and the same for a dashboard. Probe first
  that these are the only paths that return without storing.

## ALGORITHM

```
_reply: " ".join(part for part in (head, *notes) if part)
_also:  shown = [i for i in items if i]; return f"Also {label}: {', '.join(shown)}." if shown else ""
```

## DATA

`str` everywhere. Example: `Renamed worksheet 'A' → 'B'. Also updated: window, 1 action.`

## Docs (`docs/architecture/architecture.md`)

- New line in the core module list: "`replies.py`: the reply of a changing tool: `_reply` (head
  sentence and notes on one line), `_also`, `_count`". Step 6 adds `_mark_note`.
- The `sheet_refs.py` line keeps only the thumbnails ("the preview images in `<thumbnails>` that
  renaming and removing a worksheet or dashboard update").
- New rule in "Rules", word for word from the issue: "A changing tool replies through `_reply`:
  one sentence with what changed and its name, then only what the caller did not send and needs
  next (new ids, internal names, counts, side effects, warnings). It never repeats inputs. Every
  new changing tool gets a case in `tests/schema_cases` and a line in the reply snapshot."

## TESTS

- `tests/test_replies.py`: `_count` (moved), `_also` (no items, only empty items, some items),
  `_reply` (head only, empty notes left out, empty head).
- `tests/schema_cases/reply_cases_sheets.py`: `ReplyCase`s for the four tools. The rename and the
  remove each name a changed reference (`expect`), and a rename to the same name expects
  `No change:`.
- Regenerate `tests/reply_snapshot.json`: only the replies of these four tools change.
- Slow or integration tests: none
