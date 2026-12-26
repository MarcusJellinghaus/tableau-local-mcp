# Step 1: `worksheet_xml.py` — dependency, window and uuid code out of `tableau_create_worksheet`

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 1 only: write the tests below
first, then the code, until the tests and all project checks pass. No behaviour change of
`tableau_create_worksheet`. Make exactly one commit.

## WHERE

- New: `src/tableau_local_mcp/worksheet_xml.py`
- Changed: `src/tableau_local_mcp/tools/worksheets_create.py`, `.importlinter`,
  `docs/architecture/architecture.md`
- New test: `tests/test_worksheet_xml.py`

## WHAT

```python
def _new_uuid() -> str:
    """Return a new simple-id uuid in Tableau's form, "{XXXXXXXX-...}" in upper case."""

def _add_dependencies(
    view: etree._Element, ds: etree._Element, infos: Iterable[dict[str, Any]]
) -> None:
    """Add what the view needs to use the fields in ``infos`` (dicts of _resolve_field_full).

    Adds, only when missing: the datasource entry in <view><datasources>, the view's
    <datasource-dependencies datasource=…>, a copy of each field's <column> and its
    <column-instance>.
    """

def _worksheet_window(root: etree._Element, name: str, hidden: bool = True) -> etree._Element:
    """Return the sheet's <window class='worksheet'>, creating the full one when missing.

    A new window holds <cards> (left: pages, filters, marks; top: columns, rows, title)
    and a <simple-id>, as tableau_create_worksheet always wrote it.
    """
```

## HOW

- `worksheet_xml.py` imports only `lxml`, `copy`, `uuid` and `xml_helpers`.
- `.importlinter`: layer line becomes `workbook_io | dashboard_xml | action_xml | worksheet_xml`.
- `architecture.md`: add the module to the core list (“worksheet helpers shared by the worksheet
  tools: dependencies, window, uuid; later mark types and table / pane child order”) and the
  import rule `worksheet_xml` → `xml_helpers`.
- `tableau_create_worksheet` builds its view's `<datasources>` / `<datasource-dependencies>`
  through `_add_dependencies` and its window through `_worksheet_window`; both simple-ids use
  `_new_uuid`. Keep where `<windows>` is created as today (it is fixed in step 22).
- The Measure Names / Multiple Values pseudo infos stay in the tool; they are passed to
  `_add_dependencies` like any other info.

## ALGORITHM (`_add_dependencies`)

```
dss = view.find("datasources") or insert <datasources> at 0
if no dss/datasource[@name=ds.name]: add <datasource caption=… name=…>
deps = view.find(f"datasource-dependencies[@datasource='{name}']")
       or _insert_after_last(view, new deps, ("datasources", "mapsources", "datasource-dependencies"))
for info in infos:
    add deepcopy(info["column_elem"]) unless a <column> with that name exists
    add <column-instance column derivation name pivot='key' type> unless that name exists
```

`_worksheet_window`: look up `./windows/window[@class='worksheet'][@name=…]` by comparing
`get("name")` (names may hold apostrophes); else build it as today and append it to the
`<windows>` found or created as today.

## DATA

`_add_dependencies` returns nothing; `_worksheet_window` returns the window element;
`_new_uuid` returns `"{" + uuid4().upper() + "}"`.

## TESTS

- `tests/test_worksheet_xml.py`:
  - `_add_dependencies` on an empty `<view>` writes datasources, dependencies, column and
    column-instance; called twice it adds nothing new.
  - `_worksheet_window` returns an existing window unchanged and creates a full one
    (cards + simple-id, `hidden='true'`) otherwise.
  - `_new_uuid` matches `\{[0-9A-F-]{36}\}`.
- Existing `tests/test_schemas.py` and `tests/test_round_trips.py` prove the unchanged
  behaviour of `tableau_create_worksheet`.
- Slow / integration tests: none.
