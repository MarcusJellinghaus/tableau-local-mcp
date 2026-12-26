# Step 4: `tableau_get_field_dependencies` finds fields in percent-encoded expressions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 4 only. Steps 1–3 are done.
Test first (it must fail before the change), then the code, then all project checks pass.
One commit.

## Goal

The target field of a field mapping is percent-encoded in the `<link>` expression
(`Order%20Date`). The action search of `tableau_get_field_dependencies` decodes attribute text
before matching, so it finds such a field.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py`: the "Actions referencing this field" loop.
- `tests/tools/test_field_dependencies.py`.

## WHAT / HOW

- `from urllib.parse import unquote`.
- In the action loop only: `_text_contains_field(unquote(str(attr_val)))`. Worksheets, calculations
  and sets are not changed.

## ALGORITHM

```
for action in root.findall(".//action"):          # unchanged iteration
    for elem in action.iter():
        for attr_val in elem.attrib.values():
            if _text_contains_field(unquote(str(attr_val))): record action; break
```

## DATA

Reply unchanged in form; the action now appears under "Referenced in Actions".

## TESTS

`tests/tools/test_field_dependencies.py`:

- `action_workbook` fixture; filter action from `Sheet 1` to `Sheet 2` with
  `field_mappings={"Region": "Order Date"}`; `tableau_get_field_dependencies` for `Order Date`
  lists the action. (Before the change, `Order Date` appears only as `Order%20Date`.)

Slow or integration tests: none.
