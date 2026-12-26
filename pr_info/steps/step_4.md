# Step 4: Cut the `Args:`, `Returns:` and `Raises:` sections from the descriptions

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) for
issue #105. Steps 1 to 3 are done. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/app.py`
- `tests/test_app.py` (new)
- `tests/test_mcp_client.py`
- `docs/architecture/architecture.md`

## WHAT

```python
_CUT_SECTIONS = frozenset({"Args:", "Returns:", "Raises:"})

def _client_description(doc: str) -> str:
    """Return the docstring as sent to clients: dedented, without the cut sections."""
```

## HOW

- `list_tools` adds `"description": _client_description(tool.description)` to the
  `model_copy(update=...)` when `tool.description` is set; otherwise it leaves it as is.
- `import inspect` in `app.py`. The docstrings in the tool modules don't change.

## ALGORITHM

```
kept, skipping = [], False
for line in inspect.cleandoc(doc).splitlines():
    if line in _CUT_SECTIONS: skipping = True; continue
    if skipping and (not line.strip() or line[0].isspace()): continue
    skipping = False; kept.append(line)
return "\n".join(kept).strip()
```

A blank line inside a section doesn't end it; the next non-blank line without indentation
does. Sentences that start with "Returns …" and the `Examples:` / `Example tooltip_lines:`
blocks stay.

## DATA

```
"List all tables …\n\n    Args:\n        params (HyperFileInput): …\n\n    Returns:\n        str: …\n    "
→ "List all tables …"
```

## TESTS

`tests/test_app.py` (new), written first, parametrised over `(doc, expected)`:

- Indented docstring (as Python 3.11 keeps it) with `Args:` and `Returns:` → only the free text.
- The same docstring already dedented (as Python 3.13 stores it) → the same result.
- `Raises:` section is cut.
- A blank line inside a section; free text after a section stays.
- A sentence "Returns the …" in the free text stays.
- An `Examples:` block stays, indented lines included.
- A docstring without sections → only dedented and stripped.

`tests/test_mcp_client.py`:

- `test_descriptions_have_no_cut_sections` (fails before): with `hyper.enable_query_tool()`, no
  line of any listed `description` is `Args:`, `Returns:` or `Raises:`, and every description is
  non-empty.

`tests/test_server.py` (descriptions non-empty, no mention of `tableau_query_hyper` without SQL)
keeps passing unchanged.

Slow or integration tests: none beyond the in-memory client sessions in `tests/test_mcp_client.py`.

## Docs

`docs/architecture/architecture.md`, section "Tool list sent to clients":

- Descriptions are the docstrings without their `Args:`, `Returns:` and `Raises:` sections.
- Rule for authors: what helps to fill in a parameter goes into its field description; what
  matters about the reply goes into the free text of the docstring.
