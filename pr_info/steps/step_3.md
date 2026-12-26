# Step 3 — Description of `tableau_save_workbook` names the exception

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` of issue #103.
> Write the test first and see it fail, then implement. Only the docstring and the README
> sentence change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`, docstring of `tableau_save_workbook`
- `tests/test_mcp_client.py`
- `README.md`, "Save workflow"

## WHAT

In the docstring's first paragraph, directly after
`A failed save leaves the file unchanged and keeps the edits in memory, so the save can be repeated.`,
add:

```
If the file was changed or removed on disk since it was read, the save is
refused and the edits are discarded.
```

## HOW

- The sentence goes in the free text, not in `Returns` or `Raises`: the tool list sent to clients
  cuts those sections. Wrap it to the paragraph's line length; a line break inside it is fine.
- `README.md`, "Save workflow": `if the workbook changed on disk since it was read` becomes
  `if the workbook was changed or removed on disk since it was read`.

## ALGORITHM

None.

## DATA

The tool description sent to clients, with whitespace normalised, contains the sentence.

## TESTS

`tests/test_mcp_client.py`, new test:

```python
def test_save_description_names_changed_or_removed_file() -> None:
    tools = {tool.name: tool for tool in _list_tools().tools}
    text = " ".join((tools["tableau_save_workbook"].description or "").split())
    assert (
        "If the file was changed or removed on disk since it was read, "
        "the save is refused and the edits are discarded."
    ) in text
```

Slow or integration tests: none.
