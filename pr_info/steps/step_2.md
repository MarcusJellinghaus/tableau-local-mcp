# Step 2: Scan the workbook and return the direct uses

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 2 only in
`src/tableau_local_mcp/field_uses.py`: the result types, the place table, the scan and
`_find_uses` for direct uses. Write the tests first, then the code. Update the
`field_uses.py` bullet and import line in `docs/architecture/architecture.md`. One
commit.

## WHERE

- `src/tableau_local_mcp/field_uses.py`
- `tests/test_field_uses.py`
- `docs/architecture/architecture.md`

## WHAT

```python
@dataclass(frozen=True)
class _Use:
    role: str            # "use", "describes", "organised in"
    kind: str            # "sheet", "dashboard", "story", "datasource", "formula", "bin",
                         # "group", "set", "parameter", "field", "action", "folder",
                         # "hierarchy", "workbook"
    name: str            # sheet, field, action, folder or datasource name; "" for workbook
    place: str           # "rows", "filter", "Top N", "other: <tag>", ...
    direct: bool = True
    via: str = ""        # indirect only (step 4)

@dataclass(frozen=True)
class _Ref:              # one reference found by the scan
    key: tuple[str, str] | None     # (ds name, stored name); None for a caption reference
    caption: str                    # caption references only
    owner: str                      # "field", "set", "both"
    use: _Use
    field: etree._Element | None    # the column or group of a datasource it stands in

_PLACES: dict[str, tuple[str, str]]       # tag -> (place, role)
_ENCODINGS: dict[str, str]                # child tag of <encodings> -> place

def _scan(root: etree._Element) -> list[_Ref]: ...
def _find_uses(root: etree._Element, ds: etree._Element, elem: etree._Element) -> list[_Use]: ...
```

A private frozen `_Ctx` (context ds, kind, name, field, place, role, mode) is passed down
the recursive walk and changed with `dataclasses.replace`.

## HOW

Imports added: `_ACTION_TAGS` from `action_xml`, `_sets` from `set_xml`, `_SORT_TAGS`
from `xml_order`, `_ds_label` from `xml_helpers`. Update the import line in the
architecture doc.

## Rules of the scan

Owner (kind, name), from the element entered:

- direct child of `<worksheets>` → sheet; `<worksheet>` anywhere else is skipped.
- child of `<dashboards>` → `story` when `type='storyboard'`, else `dashboard`.
- an action tag (`_ACTION_TAGS`) → action, caption or name.
- top-level datasource → datasource (`_ds_label`); its direct `<column>` → parameter (in
  Parameters), formula (`calculation class='tableau'`), bin (`bin`), group
  (`categorical-bin`), else field; its direct `<group>` → set (in `_sets(ds)`) or group;
  `<folder>` → folder, `<drill-path>` → hierarchy, each with its `name`.
- any other top-level child of `<workbook>` → workbook, "".

Context datasource for bare chains: a top-level datasource is its own; a sheet's is the
top-level datasource its `view/datasources/datasource` names first; a `<filter>`'s is the
datasource of its `column` (`_stored_parts`); in `<datasource-dependencies>` the one its
`datasource` attribute names.

Place and role: the first entered tag found in `_PLACES` sets them (child of
`<encodings>` through `_ENCODINGS`: `text` → label, `lod` → detail, `wedge-size` → angle,
others by tag). Initial table, steps 6 to 8 confirm each label: rows, cols → columns, pages,
filter (under `<extract>` → extract filter), slices → filter, `_SORT_TAGS` → sort,
default-sorts → (default sort, describes), reference-line / reference-band /
distribution-band → reference line, title / subtitle → title, customized-tooltip →
tooltip text, customized-label → label text, annotation, table-calc → table
calculation, a `<style>` `encoding` → (colours, describes; default colours in a
datasource), `format` → (number format, describes), folder and drill-path → (folder /
hierarchy, organised in), relationship, datasource-relationships → blending, zone by
`type-v2` (text → text, filter → filter card, paramctrl → parameter control). Attribute
overrides: `expression` of a `groupfilter` → Top N; `using` → role use. No entry →
`other: <tag of the element holding the reference>`, role use.

Skipped: `<connection>` (only the text of its `relation[@type='text']` is read, and only
chains whose first name is `[Parameters]`), every other `<relation>`,
`<metadata-records>`, `<thumbnails>`, `<windows>`; in `<datasource-dependencies>` only
`<table-calc>` subtrees are read; a `column-instance`'s own attributes; every
`caption` attribute; the `name` attribute of the owner element itself (sheet,
dashboard, story, action).

Member groupfilters of a filter on `[:Measure Names]`: the quotes are stripped and each
member is reported as a `filter` use of the sheet. Step 3 changes this: when
`_measure_values` returns measures for the sheet, they are reported as Measure Values
instead.

Read per element: every other attribute (`formula` and `expression` as formulas) and the
element text. Captions are no references, with two exceptions: `param name='field-captions'` (split at `,`) and
plain `<Caption>` placeholders (`<([^<>\[\]]+)>`) in an action's `link` → caption
references. `param name='target-group'` → owner `set`.

## ALGORITHM

```
_find_uses(root, ds, elem):
    key = (ds name, elem name); accepted = {"set", "both"} if elem.tag == "group" else {"field", "both"}
    caption = elem caption or _unbracket(elem name)
    hits = [r.use for r in _scan(root) if r.field is not elem and
            ((r.key == key and r.owner in accepted) or (r.key is None and r.caption == caption))]
    return hits without repeats, in document order
```

## DATA

`_find_uses` returns `list[_Use]`, all `direct=True` in this step.

## TESTS

`tests/test_field_uses.py`:

- Field and set `[Region]` (the issue's case): sheet A `[none:Region:nk]` on rows, B
  `[io:Region:nk]` on rows, C filter on bare `[Region]`, formula InRegion `[Region]`,
  set level `[Region]`. Field → rows A, filter C, formula InRegion, set Region; set →
  rows B, filter C, formula InRegion.
- False matches: a comment, a string, an action caption, `[Parameter 10]`, a calculated
  field captioned "Share of [Amount]" (no use of Amount).
- A Measure Names filter on a sheet without `[Multiple Values]` reports its member
  fields as `filter`.
- Custom SQL: `[Parameters].[Parameter 1]` found; `[dbo].[Orders]` no use.
- Broken stored formula: the scan finishes and finds the names in it.
- Percent-encoded action link; plain `<Region>` placeholder in a URL action; highlight
  `field-captions`.
- Roles: default sort describes, its `using` field a use; sheet colours and number
  format describe; folder and hierarchy are organised in.
- The same field name in two datasources: only the asked one.
- Copies in `<datasource-dependencies>` are no use, their `<table-calc>` is.
- `<slices><column>` and the filter give one filter use.
- A worksheet nested in a story is skipped.
- An unknown tag gives `other: <tag>`.

Slow or integration tests: none.
