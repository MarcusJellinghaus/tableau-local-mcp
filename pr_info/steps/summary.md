# Issue #105: Smaller tool list — summary

## Goal

The tool list sent to clients shrinks from about 130,800 to about 87,200 characters (80 tools,
compact JSON) without losing any guidance needed to fill in a parameter. Replies are no longer
sent a second time as structured content.

## Design changes

All logic sits in one place: a small `FastMCP` subclass in `src/tableau_local_mcp/app.py`. The
tool modules keep registering on `app.mcp` exactly as today (`@mcp.tool`, `mcp.add_tool`).

| Part | What it does | Why there |
|---|---|---|
| `TableauFastMCP.add_tool` override | Forces `structured_output=False` | `@mcp.tool` calls `self.add_tool`, and `tableau_query_hyper` calls `mcp.add_tool`: one override covers all 80 tools. No output schema, no `structuredContent` copy |
| `TableauFastMCP.list_tools` override | Returns copies of the listed tools, with `_compact_schema(inputSchema)` and `_client_description(description)` | The registered tools stay unchanged. Arguments are still checked by each tool's pydantic model, never by the listed schema |
| `_compact_schema(node)` | One recursive pass that builds new dicts: drops generated `title` entries, the `description` of each `$defs` entry, `{"type": "null"}` alternatives (collapsing a single remaining alternative) and `"default": null` | Keys under `properties` and `$defs` are names and are never dropped; `default` values are data and are not walked |
| `_client_description(doc)` | `inspect.cleandoc`, then removes each block from a line that is exactly `Args:`, `Returns:` or `Raises:` up to the next non-blank, non-indented line | Docstrings stay complete in the source (ruff requires them); only the client text is cut. `cleandoc` gives the same result on Python 3.11 and 3.13 |

KISS choices:

- Helpers stay in `app.py` (lowest import layer), so `.importlinter` doesn't change.
- The `null` rule applies everywhere in the schema. No model has a required parameter that
  accepts `null` or a list of nullable items, so this equals "optional parameters lose `null`".
  `schema_name` (`tableau_describe_hyper_table`, default `"Extract"`) loses its `null` too, and
  its default stays.
- No caching: the list is computed on each `list_tools` call (cheap, once per session).
- `mcp` ships no `py.typed`, so mypy sees `FastMCP` as `Any`. If strict mypy refuses the subclass
  (`disallow_subclassing_any`), the class line gets
  `# type: ignore[misc]  # mcp ships no type information`, as `worksheets_create.py` does for its
  `title` field. The overrides then take `*args: Any, **kwargs: Any`, with no copy of the library's signature.

Server-side behaviour doesn't change: an explicit `null` keeps working where it works today,
and `tableau_create_worksheet` still refuses it for `datasource_name`, `color`, `size`, `label`
and `title`. A client that checks arguments against the listed schema refuses an explicit
`null`; leaving the parameter out always works (accepted in the issue).

## Steps

1. Subclass with the `add_tool` override (`structured_output=False`); `mcp>=1.21.1,<2`.
2. `list_tools` override and `_compact_schema`: generated titles and model descriptions.
3. `_compact_schema`: the `null` rule; eight parameter texts reworded; snapshot regenerated.
4. `_client_description`: cut the `Args:`, `Returns:` and `Raises:` sections.
5. Size budget test.

`docs/architecture/architecture.md` is updated in the step that adds each behaviour.

## Files

Modified:

- `src/tableau_local_mcp/app.py`: subclass, overrides, `_compact_schema`, `_client_description`
- `pyproject.toml`: `mcp>=1.21.1,<2`
- `src/tableau_local_mcp/tools/annotations.py`: `refline_id`, `text_match` texts
- `src/tableau_local_mcp/tools/filters_datasource.py`: `field_name` text
- `src/tableau_local_mcp/tools/filters_worksheet.py`: `field_name` text
- `src/tableau_local_mcp/tools/sorts.py`: `field_name` text
- `src/tableau_local_mcp/tools/formatting.py`: `field_name` text of `SetAxisInput`
- `src/tableau_local_mcp/tools/themes.py`: `worksheet_names`, `dashboard_name` texts
- `tests/test_mcp_client.py`: client-session tests and the size budget
- `tests/tool_snapshot.json`: regenerated (only the `null` step changes it)
- `docs/architecture/architecture.md`: what the subclass does, rule for authors

Created:

- `tests/test_app.py`: unit tests of `_client_description`

Not changed: `.importlinter`, `server.py`, `tests/test_tool_snapshot.py`.
