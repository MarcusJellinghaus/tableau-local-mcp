# Step 2: clean `_.fcp.` names on a copy before every check (decision 2)

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 2 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_2.md`:
> add `clean_fcp` to `checks/read.py` and make `check_root` run every check on the cleaned
> copy. Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/checks/read.py`: `clean_fcp`.
- `src/tableau_local_mcp/checks/run.py`: `check_root` calls it first.
- `src/tableau_local_mcp/schemas/README.md`: the `_.fcp.` limit says the checker cleans
  them itself.
- New test: `tests/checks/test_check_fcp.py`.

## WHAT

```python
def clean_fcp(root: etree._Element) -> etree._Element:
    """Return a copy without `false` feature-flag names and with `true` ones unprefixed."""
```

## HOW

- `check_root(root)` starts with `root = clean_fcp(root)`. The caller's tree is never
  changed, which matters for the MCP tool (step 8), which passes the cached tree.
- Only element and attribute names are cleaned, not attribute values or text.

## ALGORITHM

```
_FCP = re.compile(r"_\.fcp\.[A-Za-z0-9_]+\.(true|false)\.\.\.")
copy = deepcopy(root)
for element in list(copy.iter()) whose tag is a str:
    m = _FCP.match(tag): false → remove element from its parent (keep its tail); true → strip prefix
    for name in list(element.attrib): m = _FCP.match(name): false → delete; true → set stripped name, delete old
return copy
```

## DATA

The cleaned copy; positions of the other elements may change (the comparison doesn't use
positions, decision 9).

## TESTS

`tests/checks/test_check_fcp.py`, each on hand-written XML based on the sample
(`damage` fixture):
- a `true` and a `false` prefixed attribute on a worksheet element give no schema finding;
- a prefixed manifest entry `<_.fcp.X.true...SortTagCleanup />` with a new-format sort
  gives no `manifest` finding;
- a zone with `_.fcp.X.true...type-v2='filter'` and an unknown `param` is still found;
  a `false`-prefixed duplicate attribute beside the real one gives nothing;
- a `false`-prefixed element is dropped, so it causes no finding;
- the tree passed to `check_root` is unchanged afterwards.

Slow or integration tests: none.
