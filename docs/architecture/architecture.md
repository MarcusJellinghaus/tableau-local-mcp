# Architecture

`/implementation_review` checks changes against this file.

An MCP server (stdio). Design and improve Tableau dashboards in local workbook files, the way a
person does in Tableau. Look at data only as far as the design needs it. What belongs in it:
[Scope](../scope.md).

The server has 69 tools, plus `query_extract` with `--allow-sql-queries`. All of them live in
`src/tableau_local_mcp/tools/<topic>.py`, one module per topic, each with its input models and the
helpers only it uses; for example, `tools/worksheet_shelves.py` holds `modify_shelves` and
`tools/dashboard_items.py` and `tools/dashboard_item_modify.py` add, remove and
change one dashboard item, and `tools/read_xml.py` shows one part of the workbook XML or
searches it, both on the text with its secrets hidden. `src/tableau_local_mcp/server.py` holds the registration import and
`main()`, which also registers `query_extract` when the flag is set. Every tool is listed in
[`docs/tools.md`](../tools.md), checked by `tests/test_tools_page.py`.

`__main__.py` dispatches: a first argument named in `_COMMANDS` (command name → module path)
imports that module only then and exits with its `run(argv)`; anything else imports `server` and
runs it. So a command doesn't pay for importing the server.

A tool registers on the `FastMCP` instance when its module is imported; `server.py` imports all
tool modules. The exception is `query_extract`: it has no `@mcp.tool` decorator, and `main()`
adds it through `enable_query_tool()` (`tools/extracts.py`) only with `--allow-sql-queries`. Anything
that imports the server without `main()` gets SQL off. The shared core sits in flat modules beside
`server.py`:

- `app.py`: the `FastMCP` subclass and instance the tools register on. Its `add_tool` registers
  every tool without structured output, so a reply is sent once, as text; its `list_tools` sends
  the compact tool list (see "Tool list sent to clients"). `add_tool` also wraps every tool with
  `wrap_tool` (`mcp-coder-utils`): a `ToolFailure` becomes FastMCP's `ToolError`, so the client
  gets `isError: true`, and each call gets one log line. It passes `limit_text` (`bound_text`:
  1,000 lines, 24,000 characters, 4,000 per line, ending a cut reply with a hint chosen by
  `readOnlyHint`) and `max_error_chars=4_000`; unexpected exceptions and argument validation
  errors are not limited. `app.py` is the only module that imports `ToolError`. Its
  `tool_labels` returns a tool's `ToolAnnotations` with all four labels set, `openWorldHint`
  always false.
- `state.py`: the server context (`context`): project folder, whether SQL queries are enabled
  (`allow_sql_queries`), and caches; cleared in place, never rebound
- `workbook_io.py`: check paths against the project folder; locate, parse and cache workbooks;
  `find_fingerprints` and `strip_fingerprints`, which read and write the path given, not through
  the project folder or the cache
- `fingerprints.py`: Tableau's fingerprint, imports nothing from the package: finds
  (`fingerprint_names`) and removes (`remove_fingerprints`) the 8 root attributes (`author-id`,
  `machine-id`, `license-type`, `site-id`, each also as `creator-…`) and the
  `WorkbookFingerprinting` manifest entry, plain or with the prefix
  `_.fcp.WorkbookFingerprinting.<true|false>...`. Other `_.fcp.*` names stay; names only, never
  the ID values
- `fingerprint_command.py`: the command `tableau-local-mcp fingerprint check|strip <files>`
- `twb_writer.py`: write a workbook tree in Tableau's XML style and check the content is
  unchanged; `numbered_text` returns the written lines with each element's first and last line
- `csv_workbook.py`: read a CSV file (separator, encoding, header, column types, typed cells
  with nulls) and build the tree, with its extract XML, and the package bytes of a new
  workbook from it. Headers become Tableau's inner names (`_inner_name`); a header that
  differs gets a datasource column with the header as caption
- `hyper_engine.py`: the Hyper process and `.hyper` extract paths; `_extract_bytes` builds a
  new `.hyper` file from typed rows and returns its bytes
- `extract_values.py`: a field's values in the extract. `_extract_column` finds the field's
  extract column (`ExtractColumn`: label, table, column) through the column metadata records
  of the hyper connections whose `dbname` is the extract entry (`_extract_columns`; the
  federated connection's records are read only for a live connection to the packaged
  .hyper, and then only those of its relations): `local-name` is the field, `remote-name` the
  column, `parent-name` the `<relation>` whose `table` gives the table, else no table and a
  refusal for that field only. The field is matched by caption, internal name or extract
  column; calculated fields, bins, groups, sets, parameters, unknown names, a name of several
  columns and a column without a table are refused. `_values_reply` reads the column type from
  the open connection and picks one of two kinds (`_kind`): a list for text and yes/no (at
  most 20 values per page, most rows first, ties by value), a range for numbers, dates and
  times (smallest, largest, number of values); other types are refused by name. At most two
  queries per reply. Text is grouped by its binary spelling first, then by the column's own
  collation, so a case-insensitive column shows one stable spelling. The search uses
  `POSITION(LOWER(..) IN LOWER(..))`, so `%` and `_` are plain characters
- `sheet_lookup.py`: `_worksheet_named` and `_dashboard_named`, the one rule of the joined
  tools for finding a worksheet or dashboard by name: exact name first, then ignoring case,
  only direct children of `<worksheets>` or `<dashboards>` (a story's nested `<worksheet>`
  doesn't count); the refusal lists the worksheets or dashboards. Imports only `lxml` and
  `ToolFailure`
- `xml_helpers.py`: shared XML lookups, `_own_columns` (a datasource's columns without the copies in
  `<datasource-dependencies>`), `_dependency_copies` (the copies of a field in every
  `<datasource-dependencies>`, without story-point deltas), `_field_candidates` (the search order
  of the field lookups: columns with a role, then the raw connection columns), `_field_column` (a
  complete column, role and type from the datatype, for a raw connection column),
  `_dimension_type` (the type of a dimension from its datatype), the field lookup
  `_find_column_in_ds` (returns such a new, detached column for a raw match and never changes
  the datasource), `_ref_datasource` (the datasource the first name of a reference
  chain names: internal name or unique caption), `_ref_parts` (a field ref's datasource name
  and bare instance), `_is_continuous` (whether a field on a sheet is continuous: its `type`
  in the sheet's dependencies, else a `qk` part), `_pick_datasource` (a datasource by internal
  name or caption, or the only one when none is given; Parameters doesn't count), `_ds_label`
  (a datasource's caption, else its internal name), `_parameter_column` (a parameter by caption
  or internal name, ignoring case; the refusal lists the parameters there are), `_field_caption`
  (the caption of a column reference's field or set in the datasource the reference names, for
  zone lines, filter lines and palette names) and the sheet name check `_check_sheet_name`
- `legend_xml.py`: a sheet's colour, size and shape legends, shared by
  `add_dashboard_item`, the layout tree and `modify_legend`: the legend types
  (`_LEGEND_TYPES`), the type check (`_legend_type`), the field a legend shows
  (`_legend_column`: the `column` of the first pane encoding of that type) and the attributes of a dashboard
  legend zone (`_legend_attrs`: `name`, `type-v2`, `pane-specification-id`, `param`); imports
  nothing from the package
- `formula_text.py`: formula text only, imports nothing from the package: `_split_formula` (one
  regex cuts a formula into code, strings, comments and reference chains; an unclosed bracket,
  quote or comment raises `ToolFailure`), `_chain_names`, `_is_name_chain`, `_escape_name` (a name
  in brackets, `]` as `]]`), `_unbracket` (a column name without one outer bracket pair, `]]`
  as `]`), `_split_chain` (`[a].[b].[c]` as `("[a]", "[b].[c]")`, `None` for one name) and
  `_qualifier_readings` (the readings of `prefix:name:suffix` as `_Qualifier`: one prefix first,
  then one per leading table-calc prefix moved out of the name; a one-name chain loses its
  brackets, a longer chain carries the qualifier in its last name, a trailing `:<digits>` is the
  number) and `_is_aggregate` (whether a formula is aggregated: an aggregate or table-calc
  call outside strings, comments and `{...}` spans, `MIN`/`MAX` with one argument only; a
  callback tells about each referenced field, so the reader stays text-only)
- `checks/`: the workbook checker; imports nothing else from the package. `check_file` and
  `check_root` return `Finding` objects (severity, kind, owner, message); `check_workbook`
  and the tests judge workbooks with it, and `package_changes` compares a `.twbx` with the file
  it was made from. `checks/references.py` holds `field_form_findings`: a hidden field used
  directly on a sheet, a set named like a column, and a group used through `none:`, the forms
  Tableau shows as a broken sheet or a missing set; and `tooltip_findings`, the fields on
  Tooltip that Tableau draws as an empty sheet, in two kinds: `tooltip-dimension`, a dimension
  other than a bin as `none:` (hint: `add_mark_property`, which writes `attr:`), and
  `tooltip-unsupported`, a bin, set, date part, measure without aggregation or group named
  directly (hint: `remove_mark_property`). A group through a column instance is left to
  `group-form`.
  `checks/structure.py`'s `zone_findings` also reports a filter card or legend whose worksheet
  has no zone among the dashboard's own zones (device layouts aren't checked), as a problem.
  `checks/command.py` is the command `tableau-local-mcp check <files>`
- `describe/`: the readers of what a workbook shows and how it is built, as data the reading
  tools and the command `tableau-local-mcp describe <file>` both format. `describe/sheets.py`
  reads a worksheet's filters (`_read_filter` into `_FilterValues`), its tooltip
  (`_read_tooltip` into `_Tooltip`), the fields a table calculation computes along
  (`_compute_using`) and the settings of a sheet the details show below its view: axis titles
  and fixed ranges, legends shown or hidden, and the compute using of the sheet's table
  calculations (`_sheet_settings`, fields named through the caller's `ref`).
  `describe/data_sources.py` reads fields,
  calculated fields, parameters, sets and custom SQL into dataclasses, and names connections
  (`_connection_text`) and datasources (`_datasource_names`). `describe/field_parts.py` reads
  the parts of a field beside name and type: hidden flag, description, aliases (also of
  parameter values), folder, group members, and hierarchies with their folders, for the command;
  `_detail_lines` writes the lines `list_fields` shows below the details of a field
  named, compute using included. `describe/markdown.py` writes the
  command's Markdown (`_describe_markdown`): one item per line, never cut, in file order where
  the order is part of the design, else by name; `describe/markdown_sheets.py` writes its
  worksheet, dashboard and action sections, fields by caption and zones without ids.
  `describe/command.py` is the command; it reads the file with `workbook_io._read_twb_bytes`
  and `twb_writer.xml_parser`, as the server does, and writes UTF-8 with LF line ends. Its
  modules import each other freely; it sits between `tools` and the core modules and imports
  neither `app`, `extract_values` nor `hyper_engine`, so the command starts without the MCP
  app and never loads the Hyper API
- `field_lookup.py`: look up a field given as tool input and write what a sheet needs to use
  it: references, column instances, dependencies. `_resolve_field_full` (returns a new,
  detached column for a raw match and never changes the datasource; never raises and tries the
  plain name, caption before internal name, with and without one bracket pair, columns before
  sets, before the `prefix:name:suffix` readings, internal name before caption; base prefix
  `io` reads sets only), `_field_info` (the reference and column-instance metadata of a column;
  the object-id column `[a].[b]` gets its qualifier in the last name, default `cnt`; a set is
  `[io:<set>:nk]`, derivation `InOut`; a group, a column with `calculation
  class='categorical-bin'`, is the direct `[<group>]` whatever prefix was typed, because
  Tableau shows a broken sheet for `[none:<group>:nk]`), the one prefix rule
  `_measure_prefix` (`usr` for an aggregated formula, `sum` for a row-level number, `ctd` for
  any other row-level measure; `_is_aggregated` asks `formula_text._is_aggregate`, following
  references to fields of the same datasource): `_field_info` uses it as the default and
  corrects a typed base prefix that doesn't fit (`usr` on a row-level field, any other on an
  aggregated one), with a reply `note` and the form as typed in `typed_name`, so the remove
  tools still find references an older version wrote. `_check_sheet_fields` is the gate for
  fields written into a sheet: it refuses a hidden field (only the field itself, so a hidden
  source never blocks a set, group or bin) and returns the correction notes; tooltips and
  reference lines call it directly, all other writers through `_add_dependencies`. `_sets`,
  `_match_set` and `_find_set` (the sets of a datasource and the one set lookup),
  `_add_dependencies` (runs `_check_sheet_fields` and returns its notes; adds the datasource
  entry, the view's `<datasource-dependencies>`, copies of `<column>` elements only (none for
  a set's `<group>`), for a group also the column it is built on, and a column instance for
  every field but a group, which a sheet refers to directly; each only when missing) and
  `_remove_same_field_filters` (replacing same-field filters; `[none:X:<suffix>]` and the
  direct `[X]` count as the same field, so a group's filter replaces one in the old form)
- `field_refs.py`: field references given as tool input: `_split_field_input` (the whole text
  as a field of the sheet's datasource first, else the first name of a chain as a datasource;
  an unknown one raises), `_resolve_any_field` (lookup in the datasource the input names, for
  tools that allow every datasource), `_month_hint` (month spellings for a not-found `MONTH(…)`
  of a date), `_resolve_sheet_field` (only the sheet's own datasource; another one, Parameters
  included, raises `X belongs to 'Plan', not 'Sales'.`; its `extra_prefixes` allow more
  prefixes, such as `attr` on Tooltip), `_check_prefix` (a prefix without a known derivation
  raises) and `_field_matcher` (the test whether a stored filter or sort reference names the
  input, for the removal tools and the dashboard filter: built once, so an unknown datasource
  raises before any removal; a named datasource must be the stored one, `_stored_parts` gives a
  reference without one, such as a datasource filter's `[Amount]`, to the sheet's datasource; a
  plain name matches any derivation in the stored reference's datasource, `prefix:name:suffix`
  only that form and, without a datasource, only in the sheet's datasource), and `_shelf_ref`
  (a shelf entry of `modify_shelves`, in any datasource, table-calc prefixes allowed)
- `value_keys.py`: write and compare values as Tableau writes them in alias keys and set members
- `field_columns.py`: `_editable_column`, the column the three field property tools
  (`modify_field`, alias, default format) write on; for a field stored only in
  the connection it inserts a complete `<column>` directly in the datasource
  (`_insert_in_ds_order`)
- `xml_order.py`: Tableau's child element order of a datasource, workbook, `<actions>` and
  dashboard, the tags before a filter or sort in a `<view>` (`_VIEW_PRECEDING`, `_SORT_TAGS`), the
  insert helpers `_insert_in_order`, `_insert_in_ds_order` and `_insert_after_last`, the manifest
  helpers `_manifest_has`, `_add_manifest_entry` and `_declare_marks`, the `<simple-id>` helpers
  `_new_uuid` and `_add_simple_id` (with the entry names `_SHEET_IDS` and `_WINDOW_IDS`), and the
  dashboard zone kinds (`_zone_kind`)
- `dashboard_xml.py`: dashboard lookups and zone, size, title and filter helpers, the range
  checks for sizes and zones, removing the zones of one kind and `param` on dashboards and
  stories, such as a filter's filter cards, a parameter's controls or the legends of a sheet's
  field that left its colour, size or shape encoding (`_remove_board_zones`,
  through `_remove_zones`, so containers that lost their free child are repaired) and the
  reply item naming their boards (`_board_zones_note`); placing the zone of
  `add_dashboard_item` (`_place_zone`: on top of the layout with a note when other
  zones exist, or at the end of the `horz`/`vert` container `container_id` names, sized by
  `_set_child_size`, with the notes of
  values without effect, a hidden container, a 1 px child and a container no longer even) and
  the note naming values Tableau ignores in a flow container (`_ignored_note`, also used by
  `modify_dashboard_item`); the zone kinds that belong to a worksheet
  (`_SHEET_CONTROLS`: filter cards and legends) and the refusal of one whose worksheet has no
  zone among the board's own zones (`_refuse_off_board`), as Tableau never shows it
- `title_fonts.py`: setting the fonts of an existing title or text runs
- `dashboard_sizing.py`: sizes of the children of dashboard containers, as Tableau respects
  them (it ignores `w`/`h` inside a flow container): the `size` input (`_parse_size`), the
  planner deciding per container between `distribute-evenly`, fixed pixels and the child that
  fills the rest with its fit (`_plan`, `_free_runs`); in a column, a text, title, filter
  card, parameter control or legend without a size keeps its own height (`_TEXT_LIKE`,
  `_is_content`), and in a column with such content and no free child showing a sheet, an
  unsized image or `horz`/`vert` without a sheet keeps its own height (`_OWN_HEIGHT`: never
  fixed, its share stays the room for its sized children), the last unsized blank or web page
  fills the rest without a fixed size (`_FILLS`) and neighbouring unsized children aren't
  wrapped in an inner container (`_free_runs`); the writer setting and clearing
  `layout-strategy-id`, `is-fixed` and `fixed-size` (`_write_sizes`); the sheets a zone shows
  (`_sheets_in`); the size
  of a child of a flow container set by `modify_dashboard_item`, or of a new child
  without a size (`share=None`) placed by the add tools (`_in_flow`, `_set_child_size`);
  removing zones and repairing each container that lost the child filling the rest, with the
  notes of the fits set (`_remove_zones`, `_is_free`, `_repair_container`), where removing a
  child that keeps its own height doesn't free a worksheet (`_keeps_own_height`); the note
  that a new dashboard size leaves fixed zones at their pixels (`_resize_note`)
- `dashboard_reference.py`: a dashboard's size in pixels: its fixed value in a dimension
  (`_fixed_value`) and the size every computed pixel value refers to (`_reference_size`)
- `dashboard_boxes.py`: the `x/y/w/h` shares of zones, as Tableau stores them (shares of the
  whole dashboard, also in nested containers): the children's shares inside a container's box
  (`_child_boxes`) and moving a zone with its descendants (`_move_zone`)
- `dashboard_fits.py`: the fits of sheets on a dashboard: a sheet's viewpoint on a dashboard
  (`_add_viewpoint`), its `<zoom>` (`_write_zoom`, also used for worksheet windows) and the
  fits a layout needs, merged with the sheet's own (`_apply_fits`); reading them (`_fit_word`)
- `dashboard_build.py`: the layout-tree builder: a nested tree of containers, worksheets,
  filters, legends (a `legend` node with its `mark_property`, zone from
  `legend_xml._legend_attrs`), texts, titles, parameter controls and blanks as a dashboard's zones
  (`_build_layout`, each node checked and written by `_build_zone`; once the whole tree is
  built, every filter card and legend is checked for its worksheet in the new layout with
  `_refuse_off_board`); a core module, so
  several tool modules can use it
- `dashboard_layout_xml.py`: the zone reader and formatter: a dashboard's zones with ids, kinds,
  names and positions, as zone lines for the dashboard and analysis tools
- `action_xml.py`: building workbook actions and reading what they refer to
- `action_describe.py`: what an action does (type, activation, sheets, URL, field mappings, the
  captions of a highlight's fields) and its listing line, for the listing tools
- `action_fields.py`: resolving the fields of a filter's mappings and of a highlight
- `worksheet_xml.py`: worksheet helpers shared by the worksheet tools: window, uuid,
  mark types, `_datasource_note` (names the datasource a tool picked itself among several),
  table / pane child order, first pane, mark labels, title hiding, cards on the window's
  edges, showing and removing a filter's filter box (card and `<slices>` entry),
  `_refuse_old_sorts` (the one rule of every tool that writes a sort: no new sort next to
  old-format `<sort>` elements in a workbook without `SortTagCleanup`)
- `tooltip_refs.py`: the reference a field gets on Tooltip, shared by the encoding and
  tooltip tools: before anything else, also for a typed `attr:`, a bin, a date part, a
  set, a group and a measure without aggregation are refused, as Tableau draws no chart
  with them on Tooltip; the message names a calculated field with its datatype, or
  Detail (`_refusal`); a dimension that would be `none:` becomes `attr:` (derivation
  `Attribute`), `min:` / `max:` when asked, `usr:` when its formula is aggregated
  (`_tooltip_info`); such a reference replaces
  the field's `none:` on Tooltip in every pane and its placeholders in the custom tooltip
  text, unless that `none:` is on another shelf (`_replaces_none`, `_none_refs`,
  `_on_other_shelf`, `_swap_placeholder`); a placeholder that `modify_tooltip`
  resolves to a dimension's `none:` uses the field's `attr:` on Tooltip, else its only
  `usr:` / `min:` / `max:` there, unless that `none:` is on another shelf
  (`_tooltip_placeholder`)
- `palette_xml.py`: the colour field of a sheet (`_color_field`) and where its palette is
  stored, as Tableau reads it: a continuous field's (`xml_helpers._is_continuous`: the
  field's `type`) in
  the sheet's mark style rule, any other field's in the mark style rule of its datasource,
  keyed by the bare column instance, which the datasource gets a copy of
  (`_palette_encoding`); a custom palette's colours in the workbook's `<preferences>`
  (`_workbook_palette`), named after the field (`_palette_name`). `_sheets_coloured_by` names
  the sheets sharing a colour field, `_sheet_palettes` reads the palettes a sheet shows.
  `_measure_colors` writes one `<map>` per measure into the Measure Names colour entry of the
  datasource; the other measures' maps and the palette stay. `_sheets_showing` names the
  sheets coloured by that Measure Names field that show one of the measures
- `annotation_xml.py`: the `<top-left>` and `<bottom-right>` corners of an area note
  (`_add_corners`), tied to values on Rows and Columns; `_shelf_field` classifies a shelf as
  empty, one text field or one aggregated measure and refuses every other shelf with its
  reason (several fields, Measure Names/Values, set, group, bin, date, …)
- `hierarchy_xml.py`: read and write the hierarchies (`<drill-path>`) of a datasource, for
  `modify_hierarchy`, field removal, `list_fields` and `describe`
- `set_xml.py`: tell the form of sets, read and write their members (`field_lookup` finds
  them). It also holds
  `_change_members`, `_values`, `_line` and `_wrap_in_union`, which only `modify_set`
  uses: `tools/sets.py` is at the 600-line file-size limit
- `formula_fields.py`: the fields a formula may use (`_known_fields`: own columns, raw connection
  columns, `<group>` children and `<local-name>` entries, one per stored internal name), the
  four-level matcher `_match` (exact caption, exact internal name, then both ignoring case;
  a chain's datasource comes from `xml_helpers._ref_datasource`) and `_resolve_formula`, which
  writes every reference of a formula with its field's stored internal name and raises
  `ToolFailure` for an unknown or ambiguous one; `_shown_formula` (a stored formula with
  references by caption where each caption leads back to its field, for
  `list_fields`); for new fields `_sanitize_field_name`
  (`[Calculation_<name>]`, every character outside `a-zA-Z0-9_` as `_`),
  `_unique_internal_name` (that name, numbered `_2`, `_3` when a known field has it, ignoring
  case), `_check_new_field_name` (the shared display-name check: outer spaces removed, blank or
  used names refused; with `own`, a rename skips the field itself and any entry with its stored
  name) and `_prepare_new_field` (name check, resolved formula and internal name
  in one call, before anything is inserted); `_is_calculated_field` (a direct column of the
  datasource whose `<calculation>` has `class='tableau'`) and `_self_reference_chain` (whether a
  formula leads back to a field, through calculated fields, bins, groups, sets and other
  datasources; one name table per datasource, visited fields remembered). It reads `<group>`
  children directly, because it sits beside `set_xml` and can't import it
- `field_reading.py`: the reference reading for `field_uses`: `_chains` (the bracketed
  chains of a text, raw and percent-decoded; a formula through `_split_formula`, so strings
  and comments hold none, a broken formula and any other text through `_CHAIN_RE`),
  `_all_fields` (`_known_fields` plus the sets named like a field, which it leaves out),
  `_field_names` and `_instance_columns` (the stored names and column instances of the
  workbook), `_resolve_chain` (a chain to its datasource, stored name and owner: `field`,
  `set` or `both`, through `_stored_parts`, the column instances, then
  `_qualifier_readings`) and the place tables `_PLACES`, `_ENCODINGS` and `_ZONES` (a
  dashboard's legend zones are the places `color legend`, `size legend` and `shape legend`)
- `field_rename.py`: a field's caption and the URL action placeholders that name it.
  `_placeholder_re` is the one pattern of the placeholder forms `<X>`, `<[X]>`, `<FUNC(X)>` and
  `<FUNC([X])>`, each also percent-encoded; `_link_captions` gives the names a link's
  placeholders hold, for the scan of `field_uses`. `_rename_field` writes the new caption on the
  field's `<column>` and its copies (`_dependency_copies`), and in the `field-captions` and URL
  placeholders of the workbook actions whose source sheets use the datasource (an action whose
  source names no sheet counts all worksheets) and of the datasource's own actions; an encoded
  placeholder gets the name encoded. When another datasource on those source sheets has a field
  shown with the old name, `field-captions` keeps the old entry beside the new one and the
  placeholder stays, named in the reply. The old name in a web page object's URL and in values
  saved per story point is only reported, never changed
- `field_uses.py`: where a field, parameter or set is used. `_scan` walks the workbook once
  and records every reference with
  its use (`_Use`: role `use`, `describes` or `organised in`; the owning sheet, dashboard,
  story, action (also one of a datasource), datasource, field, folder or hierarchy; the
  place from the flat table
  `_PLACES`, `other: <tag>` for an element not in it; a zone in a device layout adds the
  layout, e.g. `filter card in the phone layout`, and everything in a story point's
  `<currentDeltas>` or `<capturedDeltas>` is a `story point value`). `_measure_values`
  gives the measures a sheet shows through `[Multiple Values]` (the members of its Measure
  Names filter, else the quantitative column instances of its datasource dependencies no
  shelf, encoding, filter or sort uses, plus one used instance, sum or `usr:` first, of
  each `role='measure'` dependency left without one) and `_instance_label` their
  readable names (`SUM(Amount)`, `row count` for the table column); the scan records
  each as one `Measure Values (<derivation>)` use and does not read those members again.
  It skips connection details (but the parameters of custom SQL), `<relation>`, metadata
  records, thumbnails, window state, the copies in `<datasource-dependencies>` (but their
  `<table-calc>`), worksheets nested in a story, captions and the owner's own name. A set
  action's `target-group` has owner `set`; highlight `field-captions` and the placeholders in a
  URL action's link (`<Caption>`, also inside a function such as `<ATTR([Caption])>`, read
  through `field_rename._link_captions`) are caption references. `_find_uses` filters the scan
  for one field by datasource, stored name and owner (`_accepted_owners`: a field and a set
  of the same stored name each take their own owner and the bare name), plus the caption
  references in any datasource; a reference inside the field's own element is no use of it.
  `_indirect` adds the indirect uses from the same scan: it follows the formulas, bins,
  groups and sets that use the field, each once (so a cycle ends), and returns the places
  outside them that use a reached field, with `direct=False` and `via` the caption of that
  field
- `field_removal.py`: the check the remove tools run before they remove a calculated field,
  parameter or set. `_refuse_if_used` raises one `ToolFailure` when `_find_uses` finds a
  direct use with role `use` (values stored per story point don't count): grouped by kind,
  captions only, at most 10 names per kind, every place outside the fixed table
  `_CHANGEABLE` marked "no tool can change it", and one hint chosen by the element. A legend
  on a dashboard is changeable; when one is among the uses, the refusal adds "Remove a legend
  with remove_dashboard_item." An
  action use is changeable only for a workbook-level action whose caption no datasource
  action has. `_remove_unused` is the one entry point of the remove tools: check, then
  `_remove_with_copies`, then the element itself. The clean-up removes the field's
  `<column>` copies (`_dependency_copies`), its column instances, and every entry of the
  table `_CLEANUP` (folder items, hierarchy fields, default sorts, formats, colours, window
  cards and highlights) whose reference `_resolve_chain` resolves to the field; an emptied
  `<default-sorts>` or hierarchy goes, and so does the field's `<map>` in a Measure Names
  colour entry. A set that shares its stored name with a field takes only `InOut` instances,
  and leaves the bare-name entries to the field. Story-point values stay. The reply line names
  the folders and hierarchies the field was removed from
- `parameter_action.py`: the checks of a change-parameter action (the one form of the field on
  every source sheet, the aggregation, the types) and the XML after its source
- `value_places.py`: every place that names a value of a field (filters and sets, colours,
  sorts, nested groups, aliases; not story points), and `_follow_labels`, which renames or
  cleans up a group's labels there and syncs the group's copies, for `modify_group`;
  `modify_field(bin_size=…)` only names the places: old bin values have no new ones, and
  worksheet filters keep their bin numbers, which now stand for other bins
- `models_common.py`: input models and path types shared by several tools
- `data_source_info.py`: what a datasource reads from: its real connections, and which connection
  values a reply may show (user name hidden, as is any value or named-connection caption with an
  embedded password, user name or token; paths cut to the file name); extract state; number of
  calculated fields
- `sheet_refs.py`: the preview images in `<thumbnails>` that renaming and removing a worksheet
  or dashboard update
- `replies.py`: the reply of a changing tool: `_reply` (head sentence and notes on one line),
  `_also`, `_count`, `_mark_note` (a mark class written under another name than the given
  mark type)
- `filter_groups.py`: the filters of a worksheet's view (`_view_filters`, the one reader of
  them) and the shared filters' `filter-group` numbers: `_next_filter_group`, `_shared_sheets`
  (for `describe_workbook`) and `_sharing_note` (reply note); imports nothing from the package
- `filter_sharing.py`: replacing a sheet's filter (`_replace_filter`, both filter tools) and
  one filter shared by several sheets: its checks, the filter to join, placement and reply
- `filter_xml.py`: the XML of a categorical worksheet filter (`_categorical_filter`) and its
  members (`_member`: a string value quoted, a set's `In`/`Out` as `true`/`false`); the
  Measure Names XML of a table (`_measure_groupfilter`: the filter's members in order;
  `_measure_sort`: the `<manual-sort>` that sets the order of the measures); `_manual_sort`,
  the one `<manual-sort>` builder, also used by `add_sort`; `_measure_names_filter`
  and `_shown_measures` (the Measure Names filter of a sheet and the measures it shows, in
  order, for `modify_shelves`; `_sheet_measures` does both for a sheet's table,
  for `modify_color_palette` in `tools/color_palette.py`); imports nothing from
  the package
- `bin_values.py`: the values of a worksheet filter on a bin: `_bin_filter_values` turns start
  values into the stored bin numbers (`start = number × size`, exact fractions) or
  refuses them, also for a bin with an offset (`peg`), which Tableau's charts ignore. For
  reading, `_bin_reader` gives the converter back to start values (`bin number n` without a
  size or with an offset) and `_bin_order` sorts the stored members. The one place with that
  formula; imports `field_refs` (`_stored_parts`) and `xml_helpers` (`_field_caption`)
- `reply_stop.py`: the stopping point of the reading tools, imports nothing from the package:
  `_fit` (complete entries until the next would pass the limit, then `N of M shown, filter by
  <param>`; the first entry is always whole), `_fit_groups` (the same for grouped name lists,
  smallest group first once cut, ending after a complete name), `_wrap` (`label (N): a, b`
  over lines of `LINE_CHARS`), `_quoted` (a name holding a comma in double quotes) and
  `_matches` (the name filter of the list tools: case-insensitive substring, brackets removed).
  `STOP_CHARS = 20_000` and `STOP_LINES = 900`, closing line included, sit below the hard reply
  limits (24,000 characters, 1,000 lines) so that cut stays a rarely reached safety net
- `worksheet_view.py`: `_analyze_worksheet` reads a worksheet's visual configuration (shelves,
  marks, encodings, filters, sorts with the values of a manual order, reference lines with their
  label text, the measures behind Measure Values) into a dict, kept apart from the formatters of
  the reply: `_overview_line` (one readable line per sheet, `SUM(Amount)`), `_detail_block` (one
  `label: value` line each, fields in short form `sum:Amount:qk`; the header names every
  datasource the sheet depends on by caption, its own first), `_short_ref` (the short form; table
  calculations and fields of another datasource keep the long form `[ds].[…]`) and
  `_readable_ref` (the readable name, Measure Values with its measures). Shelves keep their
  stored nesting ` / `, crossing ` * `, side by side ` + ` (one axis each) and parentheses

`schemas/` holds Tableau's published XSD files for the `.twb` format; `checks/` and the tests
use them (source, license and limits: `schemas/README.md`).

Imports run one way: `server` → `tools` → `describe` → core modules, `hyper_engine` →
`workbook_io` → `state`, `workbook_io` → `twb_writer` and `fingerprints`, `fingerprint_command` →
`workbook_io`, `csv_workbook` → `twb_writer`, `formula_text` and `xml_helpers`,
`dashboard_xml` → `xml_helpers`, `dashboard_layout_xml` → `xml_helpers`, `action_xml` → `xml_helpers`, `action_describe` →
`action_xml` and `reply_stop`, `action_fields` → `action_xml` and `field_refs`, `worksheet_xml` → `xml_helpers`, `set_xml` → `xml_helpers` and `value_keys`,
`field_columns` → `xml_helpers`, `palette_xml` → `xml_helpers` (`_table_style_rule`,
`_ref_datasource`, `_field_caption`, `_ds_label`, `_is_continuous`, `_ref_parts`),
`formula_text` (`_unbracket`) and `filter_xml` (`_sheet_measures`),
`annotation_xml` → `xml_helpers` (`_AGGREGATIONS`, `_find_column_in_ds`),
`formula_text` (`_is_name_chain`, `_split_chain`, `_unbracket`) and `value_keys`,
`bin_values` → `xml_helpers` and `field_refs`,
`dashboard_xml`, `dashboard_layout_xml`, `action_xml`, `worksheet_xml`, `palette_xml` and
`field_columns` → `xml_order` (`palette_xml`: `_insert_in_order`, `_insert_in_ds_order`),
`dashboard_xml` → `dashboard_sizing` and `dashboard_reference`, `title_fonts` → `dashboard_xml`,
`dashboard_sizing` → `dashboard_boxes`, `dashboard_fits`, `dashboard_reference`, `xml_order`
and `replies`,
`dashboard_build` → `dashboard_xml`, `dashboard_sizing`, `dashboard_boxes`, `dashboard_fits`,
`dashboard_reference`, `legend_xml`, `xml_helpers` and `xml_order`,
`formula_fields` → `xml_helpers` and `formula_text`, `field_rename` → `action_xml`,
`formula_fields`, `xml_helpers` and `formula_text`, `field_uses` → `field_reading`,
`field_rename`, `action_xml`, `field_lookup`, `formula_fields`, `field_refs`, `xml_helpers`,
`xml_order` and `formula_text`, `field_removal` → `field_uses`, `field_reading`, `field_lookup`,
`formula_fields`, `value_places`, `set_xml` and `xml_helpers`, `value_places` → `field_uses`,
`field_reading`, `field_lookup`, `field_refs`, `set_xml` and `xml_helpers`, `field_reading` → `formula_fields`, `field_refs`,
`xml_order` and `formula_text`, `parameter_action` → `action_xml`, `field_uses`,
`field_reading`, `field_lookup`, `field_refs`, `xml_helpers` and `formula_text`, `filter_sharing` → `dashboard_xml`,
`field_lookup`, `field_refs`, `filter_groups`, `formula_text`, `replies`, `sheet_lookup`, `worksheet_xml`,
`xml_helpers` and `xml_order`, `dashboard_xml` and
`formula_fields` may import `field_refs`, `extract_values` → `formula_fields` and
`formula_text`, `worksheet_view` → `field_reading`, `field_uses`, `palette_xml`,
`field_refs`, `xml_helpers`, `xml_order`, `reply_stop`, `value_keys` and `formula_text`,
`field_refs` → `field_lookup`, `xml_helpers` and `formula_text`, `set_xml` and `worksheet_xml` →
`field_lookup`, `tooltip_refs` → `field_lookup` and `formula_text`, `field_lookup` →
`xml_helpers`, `xml_order` and `formula_text`, `xml_helpers` → `formula_text`, `hierarchy_xml` →
`formula_text` and `xml_order`.
`legend_xml` sits in the lowest-but-one layer beside `xml_helpers`.
`checks` sits in the lowest layer beside `formula_text`: it imports nothing else from the
package, so it shares no code with the modules that change workbooks; its modules import each
other freely. `fingerprints` sits in the same layer, so `checks` can't use it, and `check` doesn't
report fingerprints.
Tool modules don't import `server` or each other. No core module imports `server` or `tools`.
import-linter enforces these rules (`.importlinter`).

## Data flow

- Every file path from a caller passes `_check_path`, which uses `mcp-coder-utils`. It returns the
  one resolved path that is the key in all caches, whatever spelling the caller used. A refused path
  raises `ToolFailure` naming the project folder. After the resolve, `_check_path` checks the file
  type on the resolved path, in any letter case: `.twb`/`.twbx`, for the Hyper tools
  `.hyper`/`.twbx`, for the CSV argument of `create_workbook` `.csv`; a `.bak` of a
  workbook or extract gets its own message. Order: path, type, existence. A wrong type
  raises `ToolFailure` naming the path as given.
- A tool call parses the workbook into an `lxml` tree and caches it in `context.workbooks`. The
  `.twb` of a `.twbx` is read with `ZipFile.read` and parsed from memory, never extracted.
- A file that can't be read (broken XML, entity expansion, a broken or encrypted `.twbx`, an I/O
  error) raises `ToolFailure` naming the path as the caller gave it (`_UNREADABLE`,
  `_unreadable` in `workbook_io.py`). Hyper errors name the given file and the extract, never the
  temp path (`_hyper_failure` in `hyper_engine.py`).
- Modifying tools change a deep copy of the cached tree and store it through `_store_workbook` only
  on success, so a call that fails or changes nothing leaves the cached workbook as it was. Nothing
  is written to disk. `create_workbook` is the exception. Its order of work: read the
  CSV, its column types, its typed rows, the extract's bytes (`_extract_bytes`), the tree, the
  package in memory (`<stem>.twb`, `Data/<name>.csv`, `Data/Extracts/<name>.hyper`). It writes
  the package with `open(…, "xb")`, so an existing file is never replaced, and deletes a partial
  file after an error. It then clears the cache entry of the target path, so a stale cached tree
  with unsaved edits can't win over the new file. `_extract_bytes` builds the `.hyper` in its
  own folder in the server's temp folder, deleted also after an error; a Hyper error while
  building becomes its own message, naming the target and no path.
- The changed-on-disk check compares the file's mtime and size (`_file_stamp`).
- `check_workbook` (`tools/workbook_check.py`) reads `context.workbooks` and
  `context.disk_state` directly, never through `_parse_workbook` or `_check_unchanged`: it caches
  nothing and never discards edits. Edits exist when the cached tree's `_tree_hash` differs from
  the stored one; then it checks the tree in memory, with the package of the file on disk, and
  compares with the file's findings only while the file's stamp is unchanged; otherwise it reads
  only the file's entry names, and a file it can't open counts as missing.
- Hyper extracts are extracted only through the path `ZipFile.extract` returns, never by joining the
  raw entry name.
- `save_workbook` writes through `_save_workbook_to_disk` (`workbook_io.py`), atomically, in
  this order:
  1. the file changed on disk → refused;
  2. nothing changed since the read (`_tree_hash` equals the hash stored at parse time) → no write,
     no backup, a reply that is not an error;
  3. the file is read-only → refused;
  4. a deep copy of the tree loses its fingerprint (`remove_fingerprints`); the cached tree keeps
     it;
  5. `workbook_bytes` (`twb_writer.py`) indents a copy of the tree, writes it in Tableau's style
     with the source file's line endings, and checks its output against the copy (c14n2); a
     difference raises before anything is written;
  6. the complete file is written as a temp file in the workbook's folder (`fsync`, original file
     mode);
  7. the disk is checked again;
  8. the optional `.bak` is made (never overwriting one);
  9. `os.replace`, and only then the cache entry is dropped.

  Steps 5 and 6 are `_write_temp`, which `strip_fingerprints` shares; it keeps its own read-only
  check and `os.replace`, with no `.bak` and no cache. Like the save, it guards against a file
  changed on disk: it records the file's stamp when it reads the file and refuses to replace the
  file if that stamp has changed before the write.
- A save error raises `ToolFailure`. Only a failed disk check discards the edits; every other
  failure keeps them.
- `save_workbook` with `discard_edits` writes nothing: `_discard_edits` (`workbook_io.py`)
  tells by `_tree_hash` whether the cached tree holds edits, then drops the cache entry through
  `_forget_workbook`. It never reads or checks the file, so a file changed or removed on disk is
  discarded too; the next tool call reads the file again.
- For a `.twbx` (a ZIP) it rebuilds the archive from the source workbook: every entry is written with
  a copy of its source `ZipInfo`, the archive comment is copied, and only the `.twb` entry it read
  gets new data.
- Hyper tools read `.hyper` extracts through the Tableau Hyper API, a local process. A
  `query_extract` query is checked by `_check_sql` first, then runs on a temp copy in a Hyper
  process started with `external_file_blacklist="*"` and `database_dir_whitelist=<copy's folder>`.
- Hyper logs and extracts live in one temp folder per server, created on first use and deleted on
  exit (`atexit`). Each `.twbx` gets one folder in it, with one subfolder per extract. When the
  workbook changes on disk, its whole folder is deleted at once.

## Tool list sent to clients

`TableauFastMCP.list_tools` (`app.py`) sends copies of the registered tools. Their input schemas
lose the generated `title` entries and the descriptions of the input models (`_compact_schema`);
parameter names and descriptions, `default` values and the annotations stay. The registered tools
stay unchanged, and each tool's pydantic model, not the listed schema, checks the arguments.

Optional parameters are listed without the `null` alternative and without `"default": null`.
Leaving a parameter out always works. An explicit `null` is accepted wherever the tool's model
allows it (`create_worksheet` refuses it for `data_source_name`, `color`, `size`, `label`
and `title`), but a client that checks arguments against the listed schema refuses it.
Parameter texts therefore say "If omitted, …", not "If None, …".

Descriptions are the tool docstrings without their `Args:`, `Returns:` and `Raises:` sections
(`_client_description`); the docstrings in the source stay complete. Rule for authors: what helps
to fill in a parameter goes into its field description; what matters about the reply goes into
the free text of the docstring.

## Rules

- Every input model, nested ones included, inherits `ToolInput` (`models_common.py`,
  `extra="forbid"`), so an input the model doesn't know is refused.
- Every tool is `async`, takes one pydantic model, is named `<verb>_<thing>`, the same as its
  Python function (words: see [Scope](../scope.md)), and sets the MCP annotations truthfully:
  all four labels, through `tool_labels` or a full `ToolAnnotations`.
  `tests/test_tool_labels.py` checks `readOnlyHint` and `idempotentHint` against the tools'
  behaviour; `tests/tool_snapshot.json` guards `destructiveHint`.
- Tools return text on success. Every expected failure raises `ToolFailure` with a message
  without an `Error:` prefix; no `except Exception` turns exceptions into text. Unexpected
  exceptions propagate and are logged by the wrapper. A reply that reports the requested state
  already in place, a note, or an empty list is not an error.
- A changing tool replies through `_reply`: one sentence with what changed and its name, then
  only what the caller did not send and needs next (new ids, internal names, counts, side
  effects, warnings). It never repeats inputs. Every new changing tool gets a case in
  `tests/schema_cases` and a line in the reply snapshot; the case's result must pass the schema
  and add no checker finding (`tests/schema_cases/test_schema_cases.py`). The exception is
  `create_workbook`: it starts from no workbook, so its tests run `check_workbook`.
  Sequences of calls with a reason are pairs in `tests/schema_cases/test_pair_cases.py`, not in
  `CASES`.
- The server reads and writes only inside `--project-dir`; temp folders and the `--log-file` file
  are the exceptions. The commands `check`, `describe` and `fingerprint` have no `--project-dir`
  and read any path given; `fingerprint strip` also writes it.
- Paths that are only written into workbook XML (e.g. a connection's `filename`) are not checked.
- Connection attributes reach a reply only through the allow list of `data_source_info.py`; user
  names, passwords, tokens and connect strings never do.
- `read_xml` hides values in a copy of the tree before it shows or searches anything: on a `connection`
  element every attribute outside the allow list `_CONNECTION_ATTRS` (`data_source_info.py`); the
  allowed ones, `repository-location` attributes and `named-connection` captions as
  `_shown_value` shows them; the `value` of `customization` and of an extension `setting`; and
  the root's fingerprint attributes. Names are compared without the `_.fcp.…` prefix.
- Only `save_workbook` changes a user's workbook on disk; `create_workbook` writes a
  new one and never replaces a file. The exception is the command `fingerprint strip`, which
  replaces a file with the same file without its fingerprint. On a file that a running server
  holds with unsaved edits, it changes the file's stamp, so the server refuses the next save and
  discards those edits.
- Children of a datasource, workbook, dashboard, a worksheet's `<table>` (`_TABLE_ORDER`) or
  `<pane>` (`_PANE_ORDER`) follow Tableau's element order: insert through `_insert_in_order`.
- Filters and sorts in a worksheet's `<view>` go in through `_insert_after_last(view, elem, _VIEW_PRECEDING)`.
- A feature entry in the workbook's `<document-format-change-manifest>` goes in through
  `_add_manifest_entry`: once, in alphabetical order, and not at all when the manifest has
  `<ManifestByVersion />`. The relative date filter writes `period-type-v2` only when the
  manifest declares it (`_manifest_has(root, "ISO8601PeriodTypes")`), else `period-type`, and
  never adds `ISO8601PeriodTypes`. A new `<simple-id>` goes in through `_add_simple_id`: on
  worksheets and dashboards only when the manifest declares `SheetIdentifierTracking`, on windows
  only when it declares `WindowsPersistSimpleIdentifiers`; the two entries are never added.
  `Heatmap` is the one entry these tools add: a `<mark class='Heatmap'/>` (Density) has no older
  form, so the three mark tools call `_declare_marks` with the mark classes they wrote.
- Logging: `--log-level` (DEBUG, INFO, WARNING, ERROR, CRITICAL; default INFO) and `--log-file`.
  Without `--log-file` the log is plain text on stderr; with it, JSON lines go to the file only.
- Tool parameters are never logged: no `log_function_call` on the tools. Known limit: the `mcp`
  library logs the content of malformed requests (non-object `arguments` at WARNING, a broken
  JSON line at ERROR). Hyper's own `hyperd.log` in its temp folder is outside this rule.
- The wrapper logs one line per tool call: name, duration, outcome and exception type name; never
  parameters or the message. Argument validation errors get no line.
- The reply limit of `add_tool` is a safety net behind the stopping point of `reply_stop.py`;
  its limits stay above `STOP_CHARS` and `STOP_LINES`.
- Nothing is printed or logged to stdout: it carries the MCP protocol. The commands `check` and
  `describe` run without the server and print their results to stdout; `describe` sets UTF-8
  and LF line ends, so its output is the same bytes on every OS.
