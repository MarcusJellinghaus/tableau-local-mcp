# Step 2: the rename of a field's caption

Read `pr_info/steps/summary.md` first. Step 1 created `field_rename.py` with `_placeholder_re`.

## LLM prompt

> Implement step 2 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_2.md`:
> add `own=` to `_check_new_field_name` and write `_rename_field` in
> `src/tableau_local_mcp/field_rename.py`. Write the tests first. No tool changes yet. One
> commit.

## WHERE

- `src/tableau_local_mcp/formula_fields.py` (`_check_new_field_name`)
- `src/tableau_local_mcp/field_rename.py`
- Tests: `tests/test_field_rename.py`

## WHAT

```python
# formula_fields.py
def _check_new_field_name(
    ds: etree._Element, name: str, ds_caption: str, *, own: etree._Element | None = None
) -> str: ...
# own: the field being renamed. Fields whose element is own, or whose stored name equals
# own's name (its raw connection column), are skipped; with own the hint is always
# "Use a different name."

# field_rename.py
@dataclass
class _Renamed:
    old: str
    new: str
    copies: int = 0
    actions: list[str] = field(default_factory=list)    # captions of changed actions
    kept: list[str] = field(default_factory=list)       # actions whose link keeps the old name
    untouched: list[str] = field(default_factory=list)  # "dashboard 'X'", "story 'Y'"

def _rename_field(root: etree._Element, ds: etree._Element, col: etree._Element, new_name: str) -> _Renamed:
    """Write a new caption on a field, its copies and the actions that name it."""
```

Helpers, private to the module and small: `_affected_actions(root, ds) -> list[tuple[etree._Element, bool]]`
(the action, and whether another datasource on its source sheets has a field captioned with
the old name), `_rename_captions(value, old, new, keep) -> str`, `_untouched(root, old) -> list[str]`.

## HOW

- Imports: `_workbook_actions`, `_action_sheets`, `_command_params`, `_ACTION_TAGS` from
  `action_xml`; `_check_new_field_name`, `_known_fields` from `formula_fields`;
  `_dependency_copies`, `_ds_label` from `xml_helpers`; `_unbracket` from `formula_text`.
- Source sheets use a datasource when it is listed in `./table/view/datasources/datasource`
  of the worksheet. Only top-level worksheets count (`./worksheets/worksheet`).
- Actions inside the datasource: `ds.findall("actions/*")` with a tag in `_ACTION_TAGS`; they
  never count as shared.
- `field-captions`: the `name='field-captions'` params among `_command_params(action)`.
  Links: the `expression` attribute of the action's `<link>`.

## ALGORITHM

```
new = _check_new_field_name(ds, new_name, _ds_label(ds), own=col); old = caption or unbracketed name
if new == old: return _Renamed(old, new)
affected = _affected_actions(root, ds); holders = those whose field-captions or link hold old
if holders and any(c in new for c in ",<>[]"): raise ToolFailure(naming the first holder)
col and every _dependency_copies(root, ds name, col name) get caption=new
per affected action: field-captions via _rename_captions(keep=shared); link placeholders
  replaced unless shared (then caption goes to kept); record changed captions in actions
untouched = web zones whose url matches the old placeholder + stories whose deltas hold caption=old
```

- `_rename_captions`: pattern `(?<![^,])(\s*(?:\w+\()?)OLD(\)?\s*)(?![^,])` with `OLD` the
  escaped old name. Without `keep`, substitute `new` into each match. With `keep`, leave the
  value and append `,` plus each matched entry with `new` in it.
- Link: `_placeholder_re(re.escape(old) + "|" + re.escape(quote(old, safe="")))`; replace the
  `name` group with `new`, or with `quote(new, safe="")` when the encoded form matched.
- Web page zones: `./dashboards/dashboard//zone[@type-v2='web']`, by the `url` attribute;
  name `dashboard '<name>'`. Story points: any element with `caption == old` inside
  `currentDeltas` or `capturedDeltas`; name `story '<name>'` of the enclosing
  `dashboard[@type='storyboard']`.

Refusal text, e.g.: `'Area, sales' has a character a caption list or a link can't hold
(, < > [ ]), and action 'Mark' names 'Region'. Choose a name without these characters.`

## DATA

`_Renamed` as above; lists in document order, each name once.

## TESTS (write first)

`tests/test_field_rename.py`, each on a small workbook string:

- Caption written on the column and on every copy, including a copy under
  `<actions><datasource-dependencies>`; a story point delta copy stays.
- Formula, shelf and filter references are unchanged (internal names).
- Highlight `field-captions` `Region,MONTH(Region)` → `VAT,MONTH(VAT)`; an old name with a
  comma (`Area, sales`) in `Amount,Area, sales` is replaced as a whole.
- URL placeholders in every form of step 1, plain and percent-encoded, are rewritten.
- A URL action inside the datasource is rewritten.
- Two datasources with the caption `Region`: with the other one on the source sheets,
  `field-captions` keeps `Region` and gets `VAT` added, the link stays and the action is in
  `kept`; without it, both change; an action whose sheets use only the other datasource stays.
- Web page zone with `<Region>` in its URL: unchanged, `dashboard 'Dash'` in `untouched`; a
  story point delta with `caption='Region'`: `story 'Story 1'` in `untouched`.
- Name check: same name (no change, empty result), other letter case (written), back to the
  internal name (written), another field's caption or internal name (refused, no formula
  hint), blank (refused).
- A new name with `,` or `<`: refused when an affected action holds the old name, written
  when none does.
- `_check_new_field_name` without `own` behaves as before (existing tests in
  `tests/test_formula_fields.py` keep passing).

Slow or integration tests: none.
