# Summary: restrict all file access to a project folder (`--project-dir`) — issue #69

Part of epic #12 (Phase 2: Safety).

## Goal

The server opens and writes only files inside one project folder, given as `--project-dir`.
Each file has exactly one cache entry, whatever spelling the caller uses. A crafted `.twbx`
can't lead outside either.

## Already done in the planning step (config only)

These changes are in the plan branch. If they are still uncommitted, commit them with the plan.

- `pyproject.toml`:
  - `"mcp-coder-utils"` in `dependencies`;
  - `[tool.mcp-coder.install-from-github]` with its GitHub spec;
  - `script-directories = ["tools"]`.
- `tools/read_github_deps.py`: copied from mcp_coder.
- `.github/workflows/ci.yml`:
  - `push-checks`, `pr-checks` and `unit-tests` install `"${SPECS[@]}" ".[dev]"` in one `uv pip install --system` call;
  - file-size keeps its own install command;
  - ruff-format, ruff, mypy and pylint also check `tools`.
- `mcp-coder.toml`: the setup steps are removed, so mcp-coder's built-in `python` step runs.
- `.python-version` is `3.11`, and `uv.lock` is in `.gitignore`.

## Architectural / design changes

| Before | After |
|---|---|
| Four module-level dicts in `state.py` | One `ServerContext` instance `state.context`: `project_dir`, `workbooks`, `disk_state`, `hyper_extracts`; `clear()` empties the caches in place, the object is never rebound |
| Cache key = `os.path.expanduser(path)` as typed | Cache key = `_check_path(path)`: the `str` of the resolved path inside the project folder (`mcp_coder_utils.fs.normalize_path`) |
| Each modifying tool writes `_workbook_cache[os.path.expanduser(params.filepath)] = tree` | Each calls `_store_workbook(params.filepath, tree)`; the helper resolves the key |
| Changed-on-disk check compares `st_mtime_ns` | Compares `_file_stamp(path)` = `(st_mtime_ns, st_size)`, for workbooks, saves and `.twbx` extracts |
| `main()` takes no arguments | `main(argv=None)`: `--project-dir` is required and must be an existing folder (argparse, errors on stderr); resolved once into `state.context.project_dir` |
| Archive entries joined to the temp folder by their raw name | The path returned by `ZipFile.extract` is used (it cleans `..` and absolute entry names) |
| Extensions compared case-sensitively on the path | `.lower()` wherever the resolved path decides between `.twb`, `.twbx` and `.hyper`, including the save's output extension check |
| `XMLParser(remove_blank_text=False, strip_cdata=False)` | Plus `resolve_entities=False, no_network=True` |

**Path rules.** All rules come from `mcp-coder-utils`. The only code of our own: `expanduser`
before the check, and turning its exceptions into a `ValueError` that names the project
folder. The tools' existing `except Exception` blocks already turn that into `Error ...` text,
so no tool needs its own error handling.

**Where the check runs.** Only three code paths open or write a caller's file, so the check
runs in these places alone:

- `_parse_workbook`, which all workbook tools go through;
- `_store_workbook`;
- `_resolve_hyper_path`, which all Hyper tools go through;
- `tableau_save_workbook`, for `filepath` and `output_path`.

Paths that are only written into the workbook XML (e.g. `filename` in
`tableau_modify_connection`) are not checked. Temp folders stay outside the project folder.

**Unchanged:**

- tool names and input schemas;
- the field descriptions ("Absolute path to ...");
- the import layers: no new module. `server` → `state` is allowed by the layer order;
  `hyper_engine` imports `_check_path` and `_file_stamp` from `workbook_io`.

## Files

Created:

- `tests/test_project_dir.py`: refusals, one cache entry per file, letter case on Windows, no
  project folder set, the test over all tools, crafted archives

Modified:

- `src/tableau_local_mcp/state.py`: `ServerContext`, `FileStamp`, `context`
- `src/tableau_local_mcp/workbook_io.py`:
  - `_file_stamp` (replaces `_mtime_ns`), `_store_workbook`, `_check_path`;
  - `_parse_workbook`, `_resolve_twb_path`;
  - parser settings
- `src/tableau_local_mcp/hyper_engine.py`: `_resolve_hyper_path`
- `src/tableau_local_mcp/server.py`: `main(argv)`
- `src/tableau_local_mcp/tools/*.py`: the commit line in every modifying tool (about 25 modules);
  `workbook.py` also changes in `tableau_save_workbook`
- `tests/conftest.py`: autouse fixture (context cleared, `project_dir = tmp_path`),
  `schema_errors` lookup
- Tests that read the cache: `tests/test_failed_calls.py` (also the guard test),
  `tests/test_save_workbook.py`, `tests/test_schemas.py`, `tests/test_server.py`,
  `tests/tools/test_annotations.py`, `tests/tools/test_dashboards.py`,
  `tests/tools/test_formatting.py`, `tests/tools/test_themes.py`,
  `tests/tools/test_worksheets_modify.py`
- `README.md`, `docs/architecture/architecture.md`

## Steps

1. `_store_workbook`: one commit helper for all modifying tools (refactor; guard test rewritten).
2. `ServerContext` and `_file_stamp`: one context object; the changed-on-disk check includes size.
3. `--project-dir` at start-up: `main(argv)`.
4. The path check: `_check_path` in the parse, the store, the save and the Hyper lookup;
   extensions compared ignoring case; the test over all tools.
5. Crafted files: archive entries through `ZipFile.extract`'s return value; XML parser settings.
6. Docs: README and architecture.

## Constraints to keep in mind in every step

- CI limits files to 600 lines. `dashboard_layout.py` (586), `dashboards.py` (570) and
  `analysis_visuals.py` (560) are close to it: replace lines one for one.
- Don't repeat the path-rule tests of `mcp-coder-utils`; the tests here show that our tools
  use the check.
- The link test can't run on the user's Windows machine; it skips where links can't be
  created, and Linux CI covers it.
- `deptry src` stays green after every step: step 1 adds a DEP002 ignore for
  `mcp-coder-utils` (declared in the plan commit, unused until step 4); step 4 removes it.
