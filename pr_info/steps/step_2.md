# Step 2: the rename of a field's caption

Read `pr_info/steps/summary.md` first. Step 1 created `field_rename.py` with `_placeholder_re` and `_link_captions`.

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

Helpers, private to the module and small: `_affected_actions(root, ds, old) -> list[tuple[etree._Element, bool]]`
(the action, and whether it is shared: another datasource on its source sheets has a field
shown with the old name), `_rename_captions(value, old, new, keep) -> str`,
`_untouched(root, old) -> list[str]`.

A field is *shown with* a name when its caption equals the name, or, for a field without a
caption, its internal name without brackets equals it (that is the name Tableau shows). Exact
comparison, as Tableau matches captions in actions. Read through `_known_fields` of each
other datasource.

## HOW

- Imports: `_workbook_actions`, `_action_sheets`, `_command_params`, `_ACTION_TAGS` from
  `action_xml`; `_check_new_field_name`, `_known_fields` from `formula_fields`;
  `_dependency_copies`, `_ds_label` from `xml_helpers`; `_unbracket` from `formula_text`.
- Source sheets use a datasource when it is listed in `./table/view/datasources/datasource`
  of the worksheet. Only top-level worksheets count (`./worksheets/worksheet`).
- Source sheets of a workbook action: the sources of `_action_sheets(root, action)`. When that
  is `None` (the source names no worksheet or dashboard), the action's source sheets are all
  top-level worksheets: it is affected when any worksheet uses the datasource, and shared when
  another datasource used on any worksheet has a field shown with the old name. The action
  stores only captions, so this is the one reading that never drops a valid old name.
- Actions inside the datasource: `ds.findall("actions/*")` with a tag in `_ACTION_TAGS`; they
  never count as shared.
- `field-captions`: the `name='field-captions'` params among `_command_params(action)`.
  Links: the `expression` attribute of the action's `<link>`.

## ALGORITHM

```
new = _check_new_field_name(ds, new_name, _ds_label(ds), own=col); old = caption or unbracketed name
if new == old: return _Renamed(old, new)
affected = _affected_actions(root, ds, old)
holders = affected actions whose field-captions hold old, or, when not shared, whose link holds old
  (a shared action's link stays unchanged, so it never makes the action a holder)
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
  `name` group with `quote(new, safe="")` when the placeholder's opening delimiter is
  URL-encoded (the match starts with `%3C`, any hex case), else with `new`. The choice follows
  the delimiters, not which name alternative matched: for an old name without special
  characters both alternatives are the same text.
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
- Filter action (`tsc:tsl-filter` command) `field-captions` `Region` → `VAT`, the same way.
- URL placeholders in every form of step 1, plain and percent-encoded, are rewritten.
- `Region` → `Sales Region` in `%3CRegion%3E` and `%3CATTR%28Region%29%3E` gives
  `%3CSales%20Region%3E` and `%3CATTR%28Sales%20Region%29%3E`; in plain `<Region>` it gives
  `<Sales Region>`.
- A URL action inside the datasource is rewritten.
- Two datasources with the caption `Region`: with the other one on the source sheets,
  `field-captions` keeps `Region` and gets `VAT` added, the link stays and the action is in
  `kept`; without it, both change; an action whose sheets use only the other datasource stays.
- The other datasource's field has no caption and the internal name `[Region]`: it counts as
  shown with `Region`, so the action is shared as above.
- An action whose source names no worksheet or dashboard: with only the renamed field's
  datasource on the worksheets it changes; with another datasource on a worksheet that has a
  field shown with `Region` it is shared (`field-captions` keeps `Region` and adds `VAT`).
- Web page zone with `<Region>` in its URL: unchanged, `dashboard 'Dash'` in `untouched`; a
  story point delta with `caption='Region'`: `story 'Story 1'` in `untouched`.
- Name check: same name (no change, empty result), other letter case (written), back to the
  internal name (written), another field's caption or internal name (refused, no formula
  hint), blank (refused).
- A new name with `,` or `<`: refused when an affected action holds the old name, written
  when none does.
- A shared action (another datasource on its source sheets has a field shown with `Region`)
  whose link holds `<Region>` and that has no `field-captions` entry with `Region`: renaming
  to `Area, sales` succeeds, the link is unchanged and the action is in `kept`.
- A field stored only as a raw connection column (`cust_rgn_cd`, no `<column>` in the
  datasource): `_editable_column(ds, "cust_rgn_cd")` creates the `<column>`, `_rename_field`
  writes `caption='Customer region'` on it, the raw connection column is unchanged, and the
  name check does not refuse the rename because of that raw column (`own=` skips it).
- A group (`<column>` with `calculation class='categorical-bin'`) and a bin (`class='bin'`):
  each gets the new caption on its column and its copies.
- `_check_new_field_name` without `own` behaves as before (existing tests in
  `tests/test_formula_fields.py` keep passing).

Slow or integration tests: none.
