# Step 1: the placeholder pattern, and the scan finds every placeholder form

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 1 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_1.md`:
> create `src/tableau_local_mcp/field_rename.py` with `_placeholder_re` and `_link_captions`, give it its layer in
> `.importlinter`, and let the scan in `field_uses.py` use it. Write the tests first. One commit.

## WHERE

- New: `src/tableau_local_mcp/field_rename.py`
- Modified: `.importlinter`, `src/tableau_local_mcp/field_uses.py`
- Tests: new `tests/test_field_rename.py`; `tests/test_field_uses_scan.py`

## WHAT

```python
# field_rename.py
def _placeholder_re(name: str) -> re.Pattern[str]:
    """Return the pattern of a URL action placeholder whose field matches ``name``.

    ``name`` is a regex fragment: the escaped caption for a rename, "any name" for the scan.
    Matches <X>, <[X]>, <FUNC(X)>, <FUNC([X])>, each with its delimiters plain or
    percent-encoded (%3C %3E %5B %5D %28 %29, hex in any case). Groups: ``name`` (the field)
    and ``inner`` (everything between < and >).
    """

def _link_captions(text: str) -> list[str]:
    """Return the field names the placeholders of a URL action link name.

    Reads ``text`` as written and percent-decoded. Per placeholder: its field name and its
    whole inner text, each with one outer bracket pair removed; each name once, in order.
    """
```

## HOW

- `.importlinter`: the layer line `field_reading` becomes `field_reading | field_rename`.
- `field_rename.py`: `_link_captions` uses `_placeholder_re(r"[^<>\[\]]+?")` (module constant)
  on the text and on its `unquote`d form, and collects per match `m["name"]` and `m["inner"]`
  (one outer bracket pair removed), so `<Sales (EUR)>` and `<Profit(%)>` are still found as a
  whole and `<ATTR(Region)>` as `Region`.
- `field_uses.py`: `_PLACEHOLDER_RE` and its comment go. In `_read_captions` the link branch
  becomes `captions = [c for value in values for c in _link_captions(str(value))]`; the
  `unquote` import goes if nothing else uses it. All parsing lives in `field_rename.py`, so
  `field_uses.py` (599 lines) gets shorter, not longer, and stays under 600 lines.

## ALGORITHM

```
lt, gt = "(?:<|%3[Cc])", "(?:>|%3[Ee])"
lb, rb = r"(?:\[|%5[Bb])", r"(?:\]|%5[Dd])"
lp, rp = r"(?:\(|%28)", r"(?:\)|%29)"
inner = rf"(?P<inner>(?:\w+{lp})?{lb}?(?P<name>{name}){rb}?{rp}?)"
return re.compile(lt + inner + gt)
```

The function form needs both parentheses in the text; the pattern accepts an optional `)`
before `>` because the old regex allowed it, and a stray `)` only yields a caption that names
nothing.

## DATA

`re.Pattern[str]`; the scan still records `_Ref(None, caption, "both", use, ctx.field)`.

## TESTS (write first)

`tests/test_field_rename.py`:

- `_placeholder_re(re.escape("Region"))` finds `<Region>`, `<[Region]>`, `<ATTR(Region)>`,
  `<ATTR([Region])>`, `%3CRegion%3E`, `%3C%5BRegion%5D%3E`, `%3cATTR%28Region%29%3e`;
  `m["name"] == "Region"` in each.
- It does not match `<[federated.x].[none:Region:nk]>`, `<Regions>` or `<[ds].[Region]~na>`.
- `_link_captions`: `https://x/?r=<[Region]>&s=%3CATTR(Sales)%3E` gives `Region` and `Sales`
  (and `ATTR(Sales)`); `<Sales (EUR)>` includes `Sales (EUR)`; each name once.

`tests/test_field_uses_scan.py` (use `field_uses_book._book` / `_uses`):

- A URL action link `https://x/?r=<ATTR(Region)>` and one with `%3CATTR(%5BRegion%5D)%3E` are
  uses of `[Region]` by the action.
- A calculated field with caption `Area, sales` and the link `<[Area, sales]>` is a use of
  that field.
- A URL action inside the Sales datasource (`ds="<actions><action caption='Open' ...><link
  expression='https://x/?r=&lt;Region&gt;' /></action></actions>"`) is a use of `[Region]`.
  If this test fails and the fix does not fit into `field_uses.py` under 600 lines, write one
  line to `pr_info/.blocked.txt` and stop.
- The existing placeholder tests keep passing.

Slow or integration tests: none.
