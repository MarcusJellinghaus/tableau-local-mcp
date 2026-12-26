# Step 1: Reply snapshot with today's texts

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 1 only: a reply snapshot of every
case in `tests/schema_cases`, written with today's reply texts. No source module changes. One
commit.

## WHERE

- `tests/schema_cases/all_cases.py` (new): the `CASES` list, moved from `test_schema_cases.py`
- `tests/schema_cases/schema_case.py`: `run_call`, `start_case`, `ReplyCase`
- `tests/schema_cases/test_schema_cases.py`: imports `CASES`, `run_call` and `start_case`
- `tests/schema_cases/test_reply_snapshot.py` (new)
- `tests/reply_snapshot.json` (new, generated)

## WHAT

```python
# schema_case.py
def run_call(tool: Tool, model: type[BaseModel], args: dict[str, Any]) -> str:
    """Validate args with model and run the tool; return its reply."""

def start_case(case: Case, path: Path) -> dict[str, str]:
    """Write BASE_TWB (through case.prepare) to path, run case.setup; return {"filepath": ...}."""

@dataclass(frozen=True)
class ReplyCase(Case):
    """A call whose reply is checked: notes that must stay, and identifiers that must work."""
    expect: tuple[str, ...] = ()                     # texts the reply must contain
    absent: tuple[str, ...] = ()                     # texts the reply must not contain
    then: Callable[[str], Call] | None = None        # a call built from the reply; must succeed
```

```python
# test_reply_snapshot.py
SNAPSHOT = Path(__file__).parents[1] / "reply_snapshot.json"
REPLY_CASES: list[ReplyCase] = []   # filled by the topic steps: [*reply_cases_sheets.CASES, ...]

def _normalise(reply: str) -> str: ...          # 32 hex digits -> "<guid>"
def _replies(tmp_path: Path) -> dict[str, str]: ...
def test_replies_match_snapshot(tmp_path: Path) -> None: ...
def test_case_ids_are_unique() -> None: ...
@pytest.mark.parametrize("case", REPLY_CASES, ids=lambda c: c.id)
def test_reply_case(case: ReplyCase, tmp_path: Path) -> None: ...
```

## HOW

- `test_schema_cases.py` keeps its tests. `_run` is replaced by `run_call`, its file writing and
  setup loop by `start_case`; it still parses the workbook after `start_case` to get `before`.
- `CASES` moves to `all_cases.py` because `schema_case.py` is imported by the `cases_*.py`
  modules and can't import them back.
- `test_reply_case` runs with an empty list in this step. Check that pytest accepts an empty
  parametrize list; if not, give it a skip. The topic steps fill it.
- The update mode works like `tests/test_tool_snapshot.py`: `UPDATE_REPLY_SNAPSHOT=1` writes the
  file (indent 2, sorted keys, `newline="\n"`) and fails with a message to review the diff.

## ALGORITHM

```
replies = {}
for i, case in enumerate([*CASES, *REPLY_CASES]):
    filepath = start_case(case, tmp_path / str(i) / "case.twb")   # same file name in every reply
    replies[case.id] = _normalise(run_call(case.tool, case.model, {**filepath, **case.args}))
if UPDATE_REPLY_SNAPSHOT == "1": write SNAPSHOT, fail("review the diff")
assert replies == json.loads(SNAPSHOT)
```

`test_reply_case`: `start_case`, `run_call`, assert each `expect` text is in the reply and no
`absent` text is in it (used for e.g. the user name of `modify_connection`, the mark type note on
Bar, the hidden note on `hidden=true`); if `then`
is set, run `run_call(*case.then(reply))` with the filepath added to its args; it must not raise.

## DATA

`reply_snapshot.json`: `{"<case id>": "<reply>", ...}`, one entry per case, about 166.

## Checks before writing the snapshot

- Generate the snapshot twice. If the two files differ in anything other than the GUID that
  `_normalise` replaces, write one line to `pr_info/.blocked.txt` naming the case and stop.
- If any reply holds the temp path, write one line to `pr_info/.blocked.txt` naming the case and
  stop.

## TESTS

- New: `tests/schema_cases/test_reply_snapshot.py`
- Changed: `tests/schema_cases/test_schema_cases.py` (imports only, same tests)
- Slow or integration tests: none
