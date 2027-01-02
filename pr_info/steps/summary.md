# #269: the code uses the same words as the tools

Renaming only, no change in behaviour. One pull request, three steps.

| Step | Content |
|---|---|
| [1](step_1.md) | Input classes, their test, the schema snapshots, the tool list limit |
| [2](step_2.md) | Module and test file renames |
| [3](step_3.md) | Dataclass, function, arguments, local variables, docstrings |

## Architectural / design changes

No structural change: no symbol changes its layer, no module is split or merged.

- **New rule, enforced by a test:** the class a tool takes as `params` is `<ToolName>Input`.
- **Seven modules are renamed** to the tools' words. `.importlinter` changes for one core module.
- **One class moves:** `ReadWorkbookInput` leaves `models_common.py` and becomes
  `CheckWorkbookInput` in `tools/workbook_check.py`, its only user in `src/`.
- **Visible to clients:** input class names in the schema, and the order of a few tools in the
  tool list. Nothing else.

## Must not change

- Tool names, input names (including the argument `params`), descriptions, annotations, replies.
- Texts a client sees, even with old words ("Applied theme to …", "Datasource name …",
  the title "Apply Corporate Theme"). Tool docstrings outside `Args:`, `Returns:`, `Raises:`.
- `tests/reply_snapshot.json`: byte for byte.
- `_store_workbook`, `_parse_workbook`: tests search the source text for these names.
- The old input names in `tests/test_input_models.py`, and `set_tooltip` in `docs/scope.md`.

## Word rules

- `datasource` / `ds` **stay** in names that hold, return or write the `<datasource>` element or
  its attributes. So these stay: `_find_datasource`, `_pick_datasource`, `_ref_datasource`,
  `_find_ws_datasource`, `_sheet_datasource`, `_own_datasource`, `_level_datasource`,
  `_side_datasource`, `_select_datasource`, `_datasources`, `_datasources_named`,
  `_check_sheet_datasource`, `_datasource_names`, `_datasource_labels`, `_datasource_note`,
  `_datasource_fields`, `_datasource_section`, `_datasource_lines`,
  `_datasource_filter_lines`, everything in `checks/`, `ds_name`, `ds_caption`.
- `zone`, `caption`, `encoding` (`_ENCODING_TAGS`), `col`/`cols` for `<column>` elements **stay**.
- `datatype` **stays everywhere**: every use holds or writes the `datatype` XML attribute, so
  there is nothing to rename to `data_type`.
- `param` **stays** for `<param>` elements and `param` attributes: `action_xml.py`,
  `action_describe.py`, `field_rename.py`, `checks/`, `worksheet_xml.py`, `_add_params`,
  `_command_params`, `_target_params`, `_exclude_param`, `_quick_filter_param`, `_PARAM_LABELS`.
- `hyper` **stays** where it means the `.hyper` file or the engine.
- `_legend_type`, `_LEGEND_TYPES`, `tree` (the layout tree), helper verbs: **stay**.
- Prose "datasource" in docstrings and comments stays; only names of renamed things and
  descriptions using an old tool word change.
- Only the words above and in the lists below. No other tidying.

## Old → new names

### Input classes (step 1)

| File | Old | New |
|---|---|---|
| `tools/themes.py` | `ApplyThemeInput` | `ModifyWorkbookFormatInput` |
| `tools/tooltips.py` | `SetTooltipInput` | `ModifyTooltipInput` |
| `tools/encodings.py` | `AddEncodingInput` | `AddMarkPropertyInput` |
| `tools/encodings.py` | `RemoveEncodingInput` | `RemoveMarkPropertyInput` |
| `tools/encodings.py` | `SetLegendInput` | `ModifyLegendInput` |
| `tools/field_organization.py` | `OrganizeFoldersInput` | `ModifyFolderInput` |
| `tools/field_properties.py` | `SetFieldPropertiesInput` | `ModifyFieldInput` |
| `tools/formatting.py` | `FormatFieldInput` | `ModifyFieldFormatInput` |
| `tools/formatting.py` | `SetAxisInput` | `ModifyAxisInput` |
| `tools/formatting.py` | `SetWorksheetFormatInput` | `ModifyWorksheetFormatInput` |
| `tools/workbook.py` | `SetDatasourceCaptionInput` | `ModifyDataSourceInput` |
| `tools/color_palette.py` | `SetColorPaletteInput` | `ModifyColorPaletteInput` |
| `tools/hyper.py` | `HyperFileInput` | `ListExtractTablesInput` |
| `tools/hyper.py` | `HyperTableInput` | `DescribeExtractTableInput` |
| `tools/hyper.py` | `HyperQueryInput` | `QueryExtractInput` |
| `tools/custom_sql.py` | `CustomSqlInput` | `ListCustomSqlInput` |
| `tools/field_dependencies.py` | `FieldDependenciesInput` | `ListFieldDependenciesInput` |
| `models_common.py` | `ReadWorkbookInput` | `CheckWorkbookInput` (moves) |
| `tools/filters_datasource.py` | `AddDatasourceFilterInput` | `AddDataSourceFilterInput` |
| `tools/filters_datasource.py` | `RemoveDatasourceFilterInput` | `RemoveDataSourceFilterInput` |
| `models_common.py` | `DatasourceInput` (base) | `DataSourceInput` |
| `tools/dashboards.py` | `DashboardZoneInput` (nested) | `DashboardWorksheetInput` |

### Modules (step 2), under `src/tableau_local_mcp/`

| Old | New |
|---|---|
| `tools/themes.py` | `tools/workbook_format.py` |
| `tools/encodings.py` | `tools/mark_properties.py` |
| `tools/hyper.py` | `tools/extracts.py` |
| `tools/filters_datasource.py` | `tools/filters_data_source.py` |
| `tools/dashboard_tree.py` | `tools/dashboard_layout.py` |
| `datasource_info.py` | `data_source_info.py` |
| `describe/datasources.py` | `describe/data_sources.py` |

### Test files (step 2), under `tests/`

| Old | New |
|---|---|
| `tools/test_themes.py` | `tools/test_workbook_format.py` |
| `tools/test_encodings.py` | `tools/test_mark_properties.py` |
| `tools/test_encoding_legends.py` | `tools/test_mark_property_legends.py` |
| `tools/test_hyper.py` | `tools/test_extracts.py` |
| `tools/test_hyper_compact.py` | `tools/test_extracts_compact.py` |
| `tools/test_hyper_extracts.py` | `tools/test_extracts_multiple.py` |
| `tools/test_hyper_values.py` | `tools/test_describe_extract_table_values.py` |
| `tools/test_filters_datasource.py` | `tools/test_filters_data_source.py` |
| `tools/test_dashboard_tree.py` | `tools/test_modify_dashboard_layout.py` |
| `tools/test_dashboard_tree_sizes.py` | `tools/test_modify_dashboard_layout_sizes.py` |
| `test_datasource_info.py` | `test_data_source_info.py` |
| `describe/test_describe_datasources.py` | `describe/test_describe_data_sources.py` |

`test_hyper_engine.py` and helper files keep their names. No test function uses an old tool name.

### Other names (step 3)

Listed in [step 3](step_3.md).

## The rename script

The refactoring tools don't rename modules' uses, arguments or local variables. Steps 2 and 3
use a scratch probe: `.scratch/test_probe_269_<step>.py`, run with `run_pytest_check`
(`extra_args=["-p", "no:cacheprovider", "<probe>"]`), deleted afterwards. It renames NAME
tokens, never strings or comments. This function was run and works as described:

```python
import io
import tokenize

# never XML attributes, so keyword arguments (x=...) are renamed too
KEYWORDS_TOO = {"ds_param", "datasource_name", "filepath"}


def rename(source: str, names: dict[str, str]) -> str:
    lines = source.splitlines(keepends=True)
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    depth, hits = 0, []
    for i, tok in enumerate(tokens):
        if tok.type == tokenize.OP and tok.string in {"(", "[", "{"}:
            depth += 1
        elif tok.type == tokenize.OP and tok.string in {")", "]", "}"}:
            depth -= 1
        if tok.type != tokenize.NAME or tok.string not in names:
            continue
        if i and tokens[i - 1].string == ".":
            continue  # attribute, e.g. pytest.param
        if depth and tokens[i + 1].string == "=" and tok.string not in KEYWORDS_TOO:
            continue  # keyword argument, often an XML attribute
        hits.append((tok.start, tok.end, names[tok.string]))
    for (row, start), (_, end), new in reversed(hits):
        lines[row - 1] = lines[row - 1][:start] + new + lines[row - 1][end:]
    return "".join(lines)
```

Read and write files as bytes decoded to UTF-8, so line ends stay. Paths are relative to
`Path(__file__).resolve().parents[1]`.

**Python is 3.11:** an f-string is one string token, so names inside `{...}` are not renamed.
The type and lint checks report each as an undefined name; fix those with `edit_file`.

## Files created or modified

- **Renamed:** the 7 modules and 12 test files above.
- **Modified in `src/tableau_local_mcp/`:** `server.py`, `models_common.py`, the `tools/`
  modules in the class table plus `workbook_check.py`, and the files listed in step 3;
  further importers of renamed modules.
- **Modified in `tests/`:** importers of renamed names and modules, `test_input_models.py`,
  `test_mcp_client.py`, `test_tool_failures.py`, `test_project_dir.py`, `test_field_refs.py`,
  `tool_snapshot.json`, `description_snapshot.json`.
- **Other:** `.importlinter`, `docs/architecture/architecture.md`;
  `.large-files-allowlist` only if a file passes 600 lines.
- **Created:** nothing permanent.

## File size

`tools/hyper.py` (595 lines) and `xml_helpers.py` (597) are close to 600; longer names may wrap
lines. No split. If one passes 600, add it to `.large-files-allowlist` with a one-line reason.
