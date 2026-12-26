# Step 1 — Shared helper `_set_mark_labels` in `worksheet_xml.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only.
> Write the tests first, then the helper, and make the project's checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py` — new function after `_first_pane`
- `tests/test_worksheet_xml.py` — new tests; add `_set_mark_labels` to the existing import
- `docs/architecture/architecture.md` — the `worksheet_xml.py` bullet ("… first pane, colour
  field and its palette encoding, title hiding") also names "mark labels"

## WHAT

```python
def _set_mark_labels(pane: etree._Element, show: bool) -> None:
    """Show or clear the mark labels of a pane: <format attr='mark-labels-show'>.

    Show: exactly one <format attr='mark-labels-show' value='true'> in the pane's
    <style>/<style-rule element='mark'>, created when missing; the pane's <style> is
    its last child, as Tableau writes it. Clear: that format goes, then a style-rule
    and a pane <style> left empty. Other formats stay.
    """
```

## HOW

- Uses the module's `_PANE_ORDER` and the already imported `_insert_in_order`.
- Don't use `_table_style_rule`: it puts `<style>` right after `<view>`, invalid in a pane.
- Look up the rule with an explicit `is None` check. Don't write `next(...) or SubElement(...)`:
  an lxml element without children is falsy, so an empty rule would get a duplicate.

## ALGORITHM

```
style = pane.find("style")
if style is None: if not show: return; style = _insert_in_order(pane, "style", _PANE_ORDER)
rule = first style-rule of style with element == "mark"
if rule is None: if not show: return; rule = SubElement(style, "style-rule", element="mark")
remove every format of rule with attr == "mark-labels-show"
if show: SubElement(rule, "format", attr="mark-labels-show", value="true")
else: if rule is empty, remove it; then if style is empty, remove it from pane
```

## DATA

Returns None; changes `pane` in place.

## TESTS

`tests/test_worksheet_xml.py`, building panes with `etree.fromstring`:

- Show on `<pane><view/><mark class='Bar'/><encodings><text column='[x]'/></encodings></pane>`:
  the children are `view, mark, encodings, style` in that order, and the style serialises
  exactly as `<style><style-rule element="mark"><format attr="mark-labels-show" value="true"/></style-rule></style>`.
- Show on a pane whose `<style>` has a mark rule with `mark-color` and two
  `mark-labels-show='false'` formats → that rule's formats as `(attr, value)` are
  `[("mark-color", "#FF0000"), ("mark-labels-show", "true")]`; still one `<style>` and one rule.
- Show on a pane whose `<style>` holds an empty `<style-rule element='mark'/>` → exactly one mark
  rule, with formats `[("mark-labels-show", "true")]`.
- Clear on a pane whose only style content is the setting → the pane has no `<style>`.
- Clear on a pane with `mark-color` too → only `[("mark-color", "#FF0000")]` is left.
- Clear on a pane without `<style>` → the pane is unchanged (compare `etree.tostring`).
- Clear on a pane whose `<style>` has no mark rule (an empty `<style/>`) → the pane is unchanged
  (compare `etree.tostring`).

Slow or integration tests: none.
