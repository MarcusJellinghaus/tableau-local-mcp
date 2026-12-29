# Step 1 — Describe shows `ATTR(X)`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the test first, then the code. One commit: tests, implementation, checks passing.

## WHERE

- `src/tableau_local_mcp/field_reading.py` — `_instance_label`
- `tests/test_worksheet_view.py`

## WHAT

`_instance_label(root, ds_name, instance, instances) -> str` (unchanged signature) returns
`ATTR(<caption>)` for a column instance with derivation `Attribute`, instead of
`ATTRIBUTE(<caption>)`. All readers (`tableau_describe_workbook`, the describe command,
filter and worksheet replies) go through it.

## HOW

A module constant beside `_AS_IS`:

```python
# Derivations whose label is not the derivation in capitals
_LABELS = {"Attribute": "ATTR"}
```

## ALGORITHM

```
... unchanged up to the _AS_IS test
label = _LABELS.get(derivation, derivation.upper())
return f"{label}({caption})"
```

## DATA

`str`, e.g. `ATTR(Region)`.

## TESTS

- `tests/test_worksheet_view.py`: add a column instance
  `<column-instance column='[Region]' derivation='Attribute' name='[attr:Region:nk]' pivot='key' type='nominal' />`
  for a test (own sheet or a local copy of `_INSTANCES`) and assert
  `_readable_ref(root, "[federated.a].[attr:Region:nk]", ...) == "ATTR(Region)"`.
- Slow / integration tests: none.
