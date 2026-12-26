# Step 3: The clean-up and the entry point `_remove_unused`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 3 only. TDD: write the
tests first, then the functions in `field_removal.py`. One commit for the step. The tools
don't call the module yet.

## WHERE

- `src/tableau_local_mcp/field_removal.py`
- `docs/architecture/architecture.md` (extend the `field_removal.py` bullet)
- New: `tests/test_field_removal_cleanup.py`
- `tests/removal_samples.py` (more snippets)

## WHAT

```python
# xpath from the root, and the attribute holding the reference ("" = element text)
_CLEANUP: tuple[tuple[str, str], ...] = (
    (".//folder-item", "name"),
    (".//drill-path/field", ""),
    (".//default-sorts/*", "column"),
    (".//style-rule/format", "field"),       # number format, width, height, display, format: …
    (".//style-rule/encoding", "field"),     # default colours, colours on a sheet, fixed axis range
    (".//windows//card", "param"),
    (".//windows//highlight/color-one-way/field", ""),
)

def _remove_with_copies(root: etree._Element, ds: etree._Element, elem: etree._Element) -> None:
def _remove_unused(root: etree._Element, ds: etree._Element, elem: etree._Element) -> str:
```

## HOW

- Matching: `_resolve_chain(root, chain, own, _field_names(root), _instance_columns(root))`
  from `field_reading`. A hit counts when `(ds name, stored name)` is the field's and the
  owner is in `_accepted_owners(ds, field)` from `field_uses`, with one exception for bare
  names. For column instances that rule gives the set/field split the issue asks for: a set
  takes only `InOut` instances when a field shares the name, and all instances otherwise; a
  field leaves `InOut` alone. Folder items, hierarchy fields and default sorts store the
  bare name (e.g. `[Name]`), which resolves to owner `both`. So when a set is removed and a
  field shares its name, only hits with owner `set` count; `both` hits are skipped, and the
  field's folder, hierarchy and default-sort entries stay.
- `own` (the datasource of a bare chain): the nearest top-level `<datasource>` ancestor, else
  `_sheet_datasource(root, sheet)` of the `<worksheet>` ancestor, else None.
- Skip every element below `<currentDeltas>` or `<capturedDeltas>` (story-point values stay)
  and every element inside `elem` itself.
- The `<column>` copies come from `_dependency_copies(root, ds_name, name)`; for a set (a
  `<group>`) none are removed.

## ALGORITHM

```
field = _field_of(ds, elem); accepted = _accepted_owners(ds, field)
instances = column-instance under every <datasource-dependencies datasource=ds_name> and
            directly under ds, whose own name resolves to the field with an accepted owner
shared   = elem.tag == "group" and accepted == {"set", "both"}   # a field shares the name
targets  = [e for xpath, attr in _CLEANUP for e in root.xpath(xpath) if names the field
            and not (shared and owner == "both")]
copies   = [] if elem.tag == "group" else _dependency_copies(root, ds_name, field.name)
remove every element of instances + targets + copies (skipping deltas and elem's subtree)
remove each <default-sorts> left without children
```

`_remove_unused`:

```
uses = _refuse_if_used(root, ds, elem)
_remove_with_copies(root, ds, elem)
ds.remove(elem)
return folder note from the "organised in" uses, or ""
```

## DATA

- `_remove_unused` returns `""` or one line: `Also removed from folder 'Money' and hierarchy 'Geo'.`
  (kinds `folder` and `hierarchy` of the `organised in` uses, names in order, each once).
- Emptied `<datasource-dependencies>` and `<style-rule>` stay. The Parameters datasource is
  never removed.

## TESTS

`tests/test_field_removal_cleanup.py`, comparing the XML directly (`etree.tostring` before and
after, against an expected text):

- a field taken off its sheet: its `<column>` copy and its column instances are gone, also
  the instance directly under the datasource
- formats, colours on a sheet, default colours, `<card param=…>` and a window highlight are
  removed; another field's entries in the same `<style-rule>` stay
- the field's default sort removed; the emptied `<default-sorts>` removed; a default sort of
  another field stays
- a field in a folder and a hierarchy: entries gone, empty folder stays, the note line
- a parameter with only a leftover copy in a sheet: copy gone, Parameters datasource stays
- a set and a field with the same internal name, the field in a folder and with a default
  sort: removing the set leaves the field's copy, its non-`InOut` instances, its folder
  entry and its default sort; removing the field leaves the set's `InOut` instance
- values in a story point's `<currentDeltas>` stay
- completeness: one workbook puts the field in every `describes` and `organised in` place of
  `_PLACES` (default sort, colours, folder, hierarchy) and in a `<format>` for each attribute
  of `_FORMATS` plus one other attribute (`format: …`), with the default colours of the
  datasource. Before removal, `_find_uses` reports each of these places (so the workbook
  really covers them). After `_remove_unused`, no element outside story-point deltas names the
  field: every attribute and text of the tree is resolved with `_resolve_chain` against the
  field's `(ds name, stored name)`, and none matches. A place missing from `_CLEANUP` fails
  this test
- an unused field whose workbook has nothing else of it: only the element is removed
- `_remove_unused` on a used field raises and leaves the tree unchanged
- a schema check (the `schema_errors` fixture) on the cleaned workbook passes. If Tableau's
  schema rejects an emptied `<datasource-dependencies>` or `<style-rule>`, write one line to
  `pr_info/.blocked.txt` and stop.

Slow or integration tests: none.
