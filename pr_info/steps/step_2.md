# Step 2: Scan the workbook and return the direct uses

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 2 only in
`src/tableau_local_mcp/field_uses.py`: the result types, the owners, the context
datasources, the place table, the skip rules, the roles, the scan and `_find_uses` for
direct uses. The special references (set/field owner rule, captions and placeholders,
custom SQL, `slices`, nested worksheets) come in step 3. Write
the tests first, then the code. Update the `field_uses.py` bullet and import line in
`docs/architecture/architecture.md`. One commit.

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
    # direct and via come in step 5, the first step that reads them

@dataclass(frozen=True)
class _Ref:              # one reference found by the scan
    key: tuple[str, str] | None     # (ds name, stored name); None for a caption reference (step 3)
    caption: str                    # caption references only
    # owner comes in step 3, the first step that reads it
    use: _Use
    field: etree._Element | None    # the column or group of a datasource it stands in

_PLACES: dict[str, tuple[str, str]]       # tag -> (place, role)
_ENCODINGS: dict[str, str]                # child tag of <encodings> -> place

def _field_of(ds: etree._Element, elem: etree._Element) -> _Field: ...
def _scan(root: etree._Element) -> list[_Ref]: ...
def _find_uses(root: etree._Element, ds: etree._Element, elem: etree._Element) -> list[_Use]: ...
```

A private frozen `_Ctx` (context ds, kind, name, field, place, role, mode) is passed down
the recursive walk and changed with `dataclasses.replace`.

## HOW

Imports added: `_ACTION_TAGS` from `action_xml`, `_sets` from `set_xml`, `_SORT_TAGS`
from `xml_order`, `_ds_label` from `xml_helpers`, `_Field` from `formula_fields`. Update
the import line in the architecture doc.

`_field_of`: the `_Field` of `_all_fields(ds)` (step 1) whose `elem is elem`. The stored name and the caption
always come from it, never from `elem.get("name")`: a raw connection column takes its
name from `_field_column`, a metadata-record has no `name` attribute.

## Rules of the scan

Owner (kind, name), from the element entered:

- direct child of `<worksheets>` → sheet.
- child of `<dashboards>` → `story` when `type='storyboard'`, else `dashboard`.
- an action tag (`_ACTION_TAGS`) → action, caption or name.
- top-level datasource → datasource (`_ds_label`); its direct `<column>` → parameter (in
  Parameters), formula (`calculation class='tableau'`), bin (`bin`), group
  (`categorical-bin`), else field; its direct `<group>` → set (in `_sets(ds)`) or group;
  `<folder>` → folder, `<drill-path>` → hierarchy, each with its `name`.
- any other top-level child of `<workbook>` → workbook, "".

Context datasource for bare chains: a top-level datasource is its own; a sheet's is the
first top-level datasource other than `Parameters` that its `view/datasources/datasource`
names (Tableau often lists `Parameters` first); a `<filter>`'s is the
datasource of its `column` (`_stored_parts`); in `<datasource-dependencies>` the one its
`datasource` attribute names.

Place and role: the first entered tag found in `_PLACES` sets them (child of
`<encodings>` through `_ENCODINGS`: `text` → label, `lod` → detail, `wedge-size` → angle,
others by tag). Initial table, steps 7 to 9 confirm each label: rows, cols → columns, pages,
filter (under `<extract>` → extract filter), `_SORT_TAGS` → sort,
default-sorts → (default sort, describes), reference-line / reference-band /
distribution-band → reference line, title / subtitle → title, customized-tooltip →
tooltip text, customized-label → label text, annotation, table-calc → table
calculation, a `<style>` `encoding` → (colours, describes; default colours in a
datasource), `format` → (number format, describes), folder and drill-path → (folder /
hierarchy, organised in), relationship, datasource-relationships → blending, zone by
`type-v2` (text → text, filter → filter card, paramctrl → parameter control). Attribute
overrides: `expression` of a `groupfilter` → Top N only for an order or end groupfilter
(`function='order'` or inside `function='end'`), condition for a condition filter
(`function='filter'`); `using` → role use. A reference inside a datasource's own
field, with no `_PLACES` tag entered below it, takes its place from the owner kind
(role use): a calculated field's `formula` → `formula`, a bin's `formula` → `bin`, a
group's `column` → `group`, a set's groupfilter `level` and `expression` → `set
definition` (the Top N / condition overrides apply inside `<filter>` only). No entry →
`other: <tag of the element holding the reference>`, role use.

Skipped: `<connection>` (step 3 reads its custom SQL), every other `<relation>`,
`<metadata-records>`, `<thumbnails>`, `<windows>`; in `<datasource-dependencies>` only
`<table-calc>` subtrees are read; a `column-instance`'s own attributes; every
`caption` attribute; the `name` attribute of the owner element itself: sheet,
dashboard, story, action, and a datasource's direct `<column>` and `<group>`. So a
field's `<column name='[Region]'>` is no reference to a set `[Region]`, and a set's
`<group name='[Region]'>` is no use of the field `[Region]`.

Read per element: every other attribute and the element text, through `_chains` and
`_resolve_chain`. Only real formulas are read with `formula=True`: the `formula` of a
`<calculation>` and the `expression` of a `<groupfilter>`. Every other attribute,
including a `<link expression='https://…'>` of a URL action, is plain text
(`_CHAIN_RE`), so the `//` of `https://` is no comment start.

## ALGORITHM

```
_find_uses(root, ds, elem):
    f = _field_of(ds, elem); key = (ds name, f.name)
    hits = [r.use for r in _scan(root) if r.field is not elem and r.key == key]
    return hits without repeats, in document order
```

Step 3 adds the owner check and the caption references.

## DATA

`_find_uses` returns `list[_Use]`, all direct uses (`_Use` has no `direct`/`via` field
yet). The owner `_resolve_chain` returns is not stored in this step.

## TESTS

`tests/test_field_uses.py`:

- Places: a field on rows, a sheet filter, a sort, a formula; each with its owner kind
  and name.
- A field known only from a metadata-record (no `<column>`), on rows of a sheet: its
  use is reported.
- A raw connection column (name from `_field_column`) on rows: its use is reported.
- A field's own `<column>` (its name, its formula, its aliases) is no use of it.
- False matches: a comment, a string, an action caption, `[Parameter 10]`, a calculated
  field captioned "Share of [Amount]" (no use of Amount).
- Broken stored formula: the scan finishes and finds the names in it.
- Percent-encoded action link.
- A field referenced only in a URL action's link placeholder
  (`https://example.com/?q=<[federated.x].[none:Region:nk]>`) is reported as a use of
  kind action.
- Roles: default sort describes, its `using` field a use; sheet colours and number
  format describe; folder and hierarchy are organised in.
- The same field name in two datasources: only the asked one.
- Copies in `<datasource-dependencies>` are no use, their `<table-calc>` is.
- A bare reference in a datasource filter belongs to that datasource.
- A sheet whose `view/datasources` lists `Parameters` first: a bare chain on it
  resolves against the other datasource.
- A Top N filter (order groupfilter `expression='SUM([Amount])'`) gives place `Top N`; a
  condition filter (`function='filter'`, `expression='SUM([Amount]) > 100'`) gives
  `condition`, not `Top N`.
- Skip rules: a field that appears only in a `<connection>` `<cols><map key='[Amount]'>`,
  in `<windows>` card state (`<card param='[federated.x].[none:Region:nk]'>`), in
  `<thumbnails>` and in `<metadata-records>` has no use.
- Datasource field places: Amount in a calculated field's formula → (use, formula,
  <caption>, `formula`); in a bin's formula → (use, bin, <caption>, `bin`); Region in a
  group's `column` → (use, group, <caption>, `group`); Region in a set's groupfilter
  `level` → (use, set, <caption>, `set definition`). None of them is `other: …`.
- A Measure Names filter member (`member='"[federated.x].[sum:Amount:qk]"'`) is a
  `filter` use of the sheet (generic read; step 4 relabels it on Measure Values sheets).
- An unknown tag gives `other: <tag>`.

Slow or integration tests: none.
