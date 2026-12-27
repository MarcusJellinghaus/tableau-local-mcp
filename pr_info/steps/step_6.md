# Step 6: Command: worksheet, dashboard and action sections; shared filters; hidden links

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 6 only. Extend
`describe/markdown.py` with the worksheets, dashboards and stories, and actions (issue #126,
D5, D7, D10, D11, D15), and add `datasource_info._shown_link`. Tests first. One commit. If
`describe/markdown.py` would pass 600 lines, put the new sections into
`describe/markdown_sheets.py`.

## WHERE

- Change `src/tableau_local_mcp/describe/markdown.py`.
- Change `src/tableau_local_mcp/datasource_info.py` (`_shown_link`).

## WHAT

```python
# datasource_info.py
def _shown_link(link: str) -> str: ...

# describe/markdown.py
def _worksheet_section(root, ws, instances, labels) -> list[str]: ...
def _dashboard_section(root, db) -> list[str]: ...
def _actions_section(root, instances) -> list[str]: ...
def _readable_text(root, text, instances) -> str: ...   # formatted text on one line
```

## HOW

- Worksheets: `_analyze_worksheet` and the readable forms of `worksheet_view`
  (`_readable_ref`, `_shelf`, `_marks`, `_encodings`); filters through `_read_filter`,
  `_shared_sheets`; tooltips through `_read_tooltip`. Datasource filters go into their
  datasource's section (`### Filters`), as `tableau_list_filters` shows them.
- Dashboards: `_read_dashboard`; the `title:` line only when `_has_title_zone(db)` and the
  title text (`_readable_text` of `layout-options/title`) is not empty, as the tool's
  overview does (issue: "A dashboard title is shown only when the dashboard has a title
  zone"); zone lines like `_zone_line`, but without the id (D10),
  nested as Markdown list items, position and size kept. Image and web zones show
  `_shown_link(name)` or `link hidden`. Device layouts: one line each, name and zone count.
- Actions: `_describe_action`; sources, targets, details; field mappings by caption
  (`_readable_ref`); URL through `_shown_link`; `clearing` as stored.
- `_readable_text`: `_LINE_BREAK` (`dashboard_layout_xml`) makes one line; each chain with a
  datasource part (`_chains(text, formula=False)`, `_split_chain` not None) becomes its
  `_readable_ref`; a plain `[draft]` stays. Used for titles, text zones and tooltips. Only run
  text is read (`_runs_text`, `_extract_tooltip_text`), never a `hyperlink` attribute.
- Order (D11): sheets, dashboards and actions by name (actions by caption, equal captions by
  internal name); zones, shelves in file order; filter values sorted.

Output (excerpt):

```
## Worksheet Regions
- datasource Sales
- title: "Sales by Region"
- rows: Region
- columns: SUM(Amount)
- marks: Bar
- color: Product
- filter Region (categorical), shared with Products
  - include East
  - include West
- sort Region descending by SUM(Amount)
- reference line on SUM(Amount), label value, value average
- tooltip: custom: "Sales: SUM(Amount)"
- Viz in Tooltip: Products

## Dashboard Overview
- size 1000×800
- title: "Sales 2025"
- zones (x,y w×h in pixels):
  - layout-basic 0,0 1000×800
    - worksheet Regions 0,0 500×800
    - web link hidden 500,0 500×800

## Actions
- Filter Products: filter, on select; Regions → Products; fields Region → Region
```

`datasource` only when the workbook has several datasources besides Parameters; reference
lines without id; `hidden` for a hidden sheet.

## ALGORITHM

```
_shown_link(link):
    if "@" in link or _SECRET_KEY.search(link.partition("?")[2]): return ""   # D15
    if re.match(r"https?://", link, re.IGNORECASE): return link
    return _safe_path(link)      # a local absolute path: file name only
```

## DATA

`_shown_link` returns the link, the file name, or `""` (shown as `link hidden`).

## TESTS

- `tests/test_datasource_info.py`:
  `_shown_link` for `https://x/?region=<Region>` (shown), a query with `token=`,
  `password=` or `sig=` (hidden), a link with `@` (hidden), `C:\Users\a\logo.png` and
  `file:///C:/Users/a/logo.png` (file name), a relative `Image/logo.png` (unchanged).
- `tests/describe/test_describe_markdown.py`:
  - a worksheet section: rows, columns, marks and encodings in file order; a sort line; a
    reference line without its id (D10); a hidden sheet has the `hidden` line, a shown one
    has none; the `datasource` line appears only when the workbook has several datasources
    besides Parameters, and not with one;
  - a datasource filter appears under its datasource's `### Filters`, not in a worksheet
    section;
  - order (D11): worksheets, dashboards and actions created in unsorted order come out
    sorted by name (actions by caption, equal captions by internal name);
  - the prepared dashboard of `tests/describe_samples.py`: nested zones with positions and
    sizes, no zone ids, the filter card, the action with field captions;
  - a web zone and a URL action whose link holds a secret show `link hidden`; one without a
    secret shows the link;
  - shared filters (two sheets with one `filter-group` number, set by an XML edit): each
    filter line says `shared with <other sheet>`;
  - a tooltip and a title with a `hyperlink` run attribute: the link doesn't appear, the
    run text does; Viz in Tooltip sheet names appear; Tableau's `Æ` line break is a space;
  - a text holding `[draft]` keeps it; `<[ds].[sum:Amount:qk]>` becomes `SUM(Amount)`;
  - filter values sorted; moving a zone changes its line; renumbering zone ids changes
    nothing;
  - a dashboard title: with a title zone and a stored title, the section has the
    `title: "…"` line; the same dashboard with the title zone removed (XML edit), the title
    still stored in `layout-options`, has no `title:` line.
- Slow or integration tests: none.
