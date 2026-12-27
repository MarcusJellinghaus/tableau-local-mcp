# Step 2: Field and calculated-field readers in `describe/datasources.py`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 2 only. `tableau_list_fields`
and `tableau_list_calculated_fields` read the XML and format it in one go; split the reading
into data readers that the command will use too. No tool reply changes. Tests first. One
commit.

## WHERE

- Create `src/tableau_local_mcp/describe/datasources.py`.
- Change `src/tableau_local_mcp/tools/workbook.py` (`tableau_list_fields`),
  `src/tableau_local_mcp/tools/calc_fields.py` (`tableau_list_calculated_fields`).

## WHAT

```python
@dataclass(frozen=True)
class FieldInfo:
    key: str            # unbracketed internal name, key of _datasource_fields
    internal: str       # stored name, e.g. "[Amount]"
    caption: str        # caption, else key
    label: str          # _field_labels: caption, "caption [key]" when captions repeat
    role: str           # "?" when missing
    datatype: str       # "?" when missing
    calculated: bool    # a formula, bin or group
    number_format: str  # "" when none

@dataclass(frozen=True)
class CalcInfo:
    label: str          # as tableau_list_calculated_fields shows it today
    internal: str
    datatype: str
    kind: str           # "calculated", "bin" or "group"
    source: str         # the field of a bin or group, by caption where it leads back
    formula: str        # the formula by caption (_shown_formula); "" for bins and groups
    bin_size: str       # "size S", "size parameter P" or ""

def _read_fields(ds: etree._Element) -> list[FieldInfo]: ...
def _read_calcs(root: etree._Element, ds: etree._Element) -> list[CalcInfo]: ...
```

Move into `describe/datasources.py`: `_format_of` and `_is_calculated` from `tools/workbook.py`;
`_field_label`, `_calc_columns`, `_calc_kind`, `_source_caption`, `_formula_of` from
`tools/calc_fields.py`. Keep in the tools only what formats a reply (`_field_details`,
`_calc_details`, the grouping and matching).

## HOW

- `tableau_list_fields`: `fields = _read_fields(ds)`; match with
  `_matches(needle, f.caption, f.key)`; group by
  `f"{'calculated ' if f.calculated else ''}{f.role}s, {f.datatype}"`; count `f.number_format`.
- `tableau_list_calculated_fields`: `calcs = _read_calcs(root, ds)`; match on label and
  internal name exactly as today. Its texts that name `tableau_read_workbook_structure`
  change in step 4.

## ALGORITHM

```
_read_fields(ds):
    fields = _datasource_fields(ds); labels = _field_labels(fields)
    return [FieldInfo(key, col.get("name") or f"[{key}]", col.get("caption") or key,
                      labels[key], col.get("role","?"), col.get("datatype","?"),
                      _is_calculated(col), _format_of(col)) for key, col in fields.items()]
_read_calcs(root, ds): one CalcInfo per _calc_columns(ds), fields as _calc_details reads them
```

## DATA

Lists in datasource order, as today. `CalcInfo.formula` is shown text, never raises
(`_shown_formula` returns an unsplittable formula unchanged).

## TESTS

- `tests/describe/test_describe_datasources.py` (new): `_read_fields` on `demo.twbx` (count,
  roles, a raw connection field gets its default role, a repeated caption gets a label with
  its key, a number format); `_read_calcs` for a calculated field, a bin with size, a bin with
  size parameter, a group.
- Existing `tableau_list_fields` and `tableau_list_calculated_fields` tests pass unchanged.
- Slow or integration tests: none.
