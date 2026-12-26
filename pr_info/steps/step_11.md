# Step 11: Size budget and "no reply mentions saving"

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 11 only: the size budget on the
replies of `tests/schema_cases` and the check that no reply reminds the caller to save. No source
changes, unless the checks find a reply that still carries the reminder. One commit.

## WHERE

- `tests/schema_cases/test_reply_snapshot.py`: two new tests and the budget constants

## WHAT

```python
ZONE_LIST_TOOLS = {"tableau_create_dashboard", "tableau_build_layout_tree"}
# Measured size plus 10%. An issue that adds reply text on purpose raises the limits in its PR.
AVERAGE_LIMIT = ...          # replies of all other tools
LONGEST_LIMIT = ...
ZONE_AVERAGE_LIMIT = ...     # replies of the zone-list tools
ZONE_LONGEST_LIMIT = ...

def test_reply_size_budget() -> None: ...
def test_no_reply_mentions_saving() -> None: ...
```

## HOW

- Both tests read `tests/reply_snapshot.json`; they don't run the tools again. The snapshot
  test keeps the file current.
- The budget counts only the `CASES` replies (keys `case.id for case in CASES`), not the
  `ReplyCase`s, and splits them by `case.tool.__name__ in ZONE_LIST_TOOLS`.
- Set each limit to the measured value × 1.1, rounded up to an integer.
- Measure the average over all `CASES` replies, zone lists included. The issue expects about 45
  characters. If it is above 50, write one line with the measured average to
  `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
snapshot = json.loads(SNAPSHOT.read_text())
groups = {zone: [len(snapshot[c.id]) for c in CASES if (c.tool.__name__ in ZONE_LIST_TOOLS) == zone] for zone in (False, True)}
assert mean(groups[False]) <= AVERAGE_LIMIT and max(groups[False]) <= LONGEST_LIMIT
assert mean(groups[True]) <= ZONE_AVERAGE_LIMIT and max(groups[True]) <= ZONE_LONGEST_LIMIT
for reply in snapshot.values(): assert "tableau_save_workbook" not in reply and "Not saved" not in reply and "persist" not in reply
```

## DATA

Four integer constants.

## TESTS

- Changed: `tests/schema_cases/test_reply_snapshot.py`
- Slow or integration tests: none
