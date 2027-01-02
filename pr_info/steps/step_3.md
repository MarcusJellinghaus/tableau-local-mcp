# Step 3: the note after a bin size change

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`, and issue #275. Steps 1 and
> 2 are done. Implement step 3 only, tests first. Finish with the project's checks passing.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py` (`_set_bin_size`)
- `docs/architecture/architecture.md` (the `value_places.py` entry)
- `tests/tools/test_bin_size.py`

## WHAT

Signature unchanged:
`_set_bin_size(root, ds, col, size) -> tuple[str, list[str]]`.

## HOW

Split the places of `_value_places`; nothing is translated. Update the docstrings of
`_set_bin_size` and `modify_field`, and the architecture sentence "as old bin values have no
new ones": worksheet filters keep their bin numbers, which now stand for other bins.

## ALGORITHM

```
for place in _value_places(root, ds, col):
  sheet = enclosing <worksheet> directly under <worksheets>
  if place.kind == "filter" and sheet and place.elem level starts with "[none:":
      if place.value() != "%null%": remember sheet name; shared |= filter has filter-group
  else: owners, as today
```

## DATA

Up to two notes, each only when it has something to name:

- `Sheet filters keep their bin numbers and now show other bins: 'Sheet 1'. Set them again with add_worksheet_filter.`
  plus, if one of them is shared:
  ` For a shared filter, name all its sheets in shared_worksheet_names.`
- `Still list old bin values: set 'S', sheet 'Sheet 1' (sort).` (today's wording)

## TESTS

`tests/tools/test_bin_size.py`:

- the sample filter stores `member='1'`, not `500`; adjust the count of `500` in
  `test_places_with_old_bin_values_are_named`
- both notes with exact texts
- a shared filter adds the `shared_worksheet_names` sentence
- a filter holding only `%null%` is not named
- a filter on `min:` of the bin keeps today's wording
- filters are unchanged in the file

Slow or integration tests: none.
