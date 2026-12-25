# Step 6 — shared models → `models_common.py`, architecture doc

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 6 only: move `ReadWorkbookInput` and `DatasourceSelector` from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/models_common.py`, switch the tests' `server.DatasourceSelector` to `models_common.DatasourceSelector`, and update `docs/architecture/architecture.md` with the new layout. Code moves byte-identical. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/models_common.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/test_server.py`, `docs/architecture/architecture.md`

## WHAT

One contiguous block moves, from `class ReadWorkbookInput` to the end of `class DatasourceSelector`, just before `class AddCalculatedFieldInput`:

```python
class ReadWorkbookInput(BaseModel): ...    # filepath + validate_filepath
class DatasourceSelector(BaseModel): ...   # filepath, datasource_name + validate_filepath
```

Model names stay unchanged: the snapshot's `$defs` use them.

Module docstring: `"""Pydantic input models shared by several tools."""`

## HOW

`models_common.py` imports:

```python
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator
```

`server.py`:

- Add `from tableau_local_mcp.models_common import DatasourceSelector, ReadWorkbookInput`.
- The `# Input Models (Pydantic v2)` banner stays, because other models remain under it.
- Remove only imports the F401 measurement shows as newly unused. The pydantic imports are still used by the other models.

Tests (prefix only):

- `tests/test_server.py`: every `server.DatasourceSelector` → `models_common.DatasourceSelector`. Import `app, hyper_engine, models_common, server, state`.

`docs/architecture/architecture.md`: replace the sentence "Everything is in `src/tableau_local_mcp/server.py`: …" with a short layout, e.g.:

```markdown
`src/tableau_local_mcp/server.py` holds the tools, their pydantic input models, the remaining
helpers and `main()`. The shared core sits in flat modules beside it:

- `app.py`: the `FastMCP` instance the tools register on
- `state.py`: the caches, cleared in place, never rebound
- `workbook_io.py`: locate, parse and cache workbooks
- `hyper_engine.py`: the Hyper process and `.hyper` extract paths
- `xml_helpers.py`: shared XML lookups and `_insert_in_ds_order`
- `models_common.py`: input models shared by several tools

Imports run one way: `server` → core modules, `hyper_engine` → `workbook_io` → `state`.
No core module imports `server`.
```

The rest of the doc stays unchanged. README is not touched.

## ALGORITHM

```
edit test_server.py (prefix, import)    -> tests fail: no module models_common
create models_common.py: header, docstring, imports, moved block
server.py: delete block, import the two models
update architecture.md layout paragraph
measure header codes; set models_common.py / trim server.py header
format, run all done criteria, final search of tests/ for server.<moved name>, commit
```

## DATA

- `ReadWorkbookInput`: `filepath: str`, which must end in `.twb` or `.twbx`
- `DatasourceSelector`: `filepath: str` (same check) and `datasource_name: Optional[str] = None`
- Both use `extra="forbid"` and `str_strip_whitespace=True`.

## TESTS

- Change: `tests/test_server.py`
- Slow/integration: none
