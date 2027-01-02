# Step 10: tool list on its own page

## LLM prompt

> Implement step 10 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_10.md`.
> Write the test first, then move the tool list from `README.md` to `docs/tools.md`. Finish with
> the project's checks passing.

## WHERE

- `docs/tools.md` (new), `README.md`, `docs/architecture/architecture.md`
- `tests/test_tools_page.py` (new)

## WHAT

- Move the category table and the full tool list from `README.md` to `docs/tools.md`. Drop the
  `<details>` wrapper; adjust the heading levels.
- In `README.md`, replace the "Tools Overview" section by a short section that links
  `docs/tools.md`.
- Update the category table: add `read_xml` (show and search the XML), hierarchies, changing
  groups, go-to-sheet and parameter actions, and shared filters. Replace "dashboard filters":
  dashboards only have filter cards.
- Links on the new page are relative to `docs/`.
- `docs/architecture/architecture.md`: one sentence that every tool is listed in `docs/tools.md`,
  checked by `tests/test_tools_page.py`.

## HOW / ALGORITHM (test)

Read only the names that start a list item:

```python
names = re.findall(r"^- `(\w+)`", page, flags=re.MULTILINE)
snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
assert sorted(names) == sorted(snapshot)      # query_extract included
```

So no other list item on the page may start with a name in backticks. Add any tool the test
reports as missing.

## DATA

`names: list[str]`, each tool once.

## TESTS

- `tests/test_tools_page.py`
- Slow or integration tests: none.
