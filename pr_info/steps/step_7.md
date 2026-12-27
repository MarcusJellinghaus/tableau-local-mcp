# Step 7: report, disk/memory comparison and repair hints

Read `pr_info/steps/summary.md` first. Implements decisions 9, 10 and 13 and the reply
rules of the issue (#96 grouping, "No problems found").

## LLM prompt

> Implement step 7 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_7.md`:
> add `checks/report.py` with `HINTS`, `compare`, `group_lines` and `report`, and prove
> each hint with a test that runs the hinted tool. Tests first. One commit.

## WHERE

- New: `src/tableau_local_mcp/checks/report.py`.
- New tests: `tests/checks/test_check_report.py`, `tests/checks/test_check_hints.py`.

## WHAT

```python
HINTS: dict[str, str] = {
    "formula": "tableau_modify_calculated_field",
    "shelf": "tableau_modify_worksheet",
    "filter": "tableau_remove_worksheet_filter",
    "encoding": "tableau_remove_encoding",
    "action": "tableau_remove_action",
    "manifest": "tableau_add_sort on the same field",
    "sort": "tableau_remove_sort",
    "datasource-filter": "tableau_remove_datasource_filter",
}

def line(finding: Finding) -> str                       # text + " → <hint>" when one
def compare(disk: list[Finding], memory: list[Finding]) -> tuple[list[Finding], list[Finding]]
    # (new, old), both from memory
def group_lines(findings: list[Finding]) -> list[str]
def report(old: list[Finding], new: list[Finding] | None = None, note: str = "") -> str
```

## HOW

- `compare` counts keys before anything is removed, so two equal problems count as two.
  A problem only on disk (fixed by the edits) is in neither list (decision 10).
- `group_lines`: findings with the same (kind, message) become one line
  `"<message> (<owner>, <owner>)"` plus the hint; `×n` when an owner repeats.
- `report` text:
  - nothing → `No problems found. That doesn't prove that Tableau opens the file.`
    (followed by the warnings, if any);
  - else a head `N problems, M warnings.`, then `From the unsaved edits:` (new problems),
    `Already in the file on disk:` (old problems; with `new is None` the heading is
    `Problems:`), `Warnings:`; `note` (decision 11) is the last line.
- No hint for zones with an unknown sheet or a missing window (decision 13): their kinds
  are not in `HINTS`.

## ALGORITHM

```
left = Counter(f.key for f in disk)
for f in memory:
    if left[f.key]: left[f.key] -= 1; old.append(f)
    else: new.append(f)
return new, old
```

## DATA

`report` returns the reply text; `compare` returns two lists in memory order.

## TESTS

`tests/checks/test_check_report.py`:
- only in memory → new; only on disk → not listed; in both → old;
- an old problem stays old after another sheet was removed from memory (check_root on a
  copy with the sheet removed);
- two equal problems on disk and three in memory → two old, one new;
- grouping: the same unknown field on two sheets → one line naming both;
- clean → the `No problems found` text; warnings only → that text plus the warnings;
- `note` appears as the last line.

`tests/checks/test_check_hints.py`, one test per `HINTS` entry: build the damaged
workbook (reuse the `damage`/`damage_rich` fixtures in `tests/conftest.py` and the
snippets of `tests/check_samples.py`), confirm the finding of that
kind, run the hinted tool through the `run_tool` fixture on it, then `check_root` on the
cached tree has no finding of that kind. One more test asserts that the kinds `zone` and
`window` have no hint.

Slow or integration tests: none.
