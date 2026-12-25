# Step 5 — shared XML helpers → `xml_helpers.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (shared rules, done criteria) and this file. Implement step 5 only: move the shared XML helpers from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/xml_helpers.py`, pulling `_PREFIX_TO_DERIVATION`/`_resolve_field_full` and `_find_ws_datasource`/`_find_column_in_ds` out of their tool sections. Code moves byte-identical. No test changes. Finish with one commit.

## WHERE

- New: `src/tableau_local_mcp/xml_helpers.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Three blocks move, in this order (their order in `server.py`):

1. From `def _find_datasource` to the end of `_insert_in_ds_order`, just before the `# Tools` banner:
   ```python
   def _find_datasource(tree, datasource_name) -> tuple[etree._Element, str]: ...
   def _sanitize_field_name(name: str) -> str: ...
   # Tableau DTD element order for a datasource
   _DS_ELEMENT_ORDER = [...]
   def _insert_in_ds_order(ds: etree._Element, tag: str) -> etree._Element: ...
   ```
2. After the Set Tooltip tool: the comment `# Mapping from qualifier prefix to column-instance derivation attribute`, `_PREFIX_TO_DERIVATION = {...}`, `def _resolve_field_full(simple_name, ds_elem, ds_name)`. Then delete the now-empty `# --- Helpers for worksheet creation ---` line.
3. In the Add Sort section, between `class AddSortInput` and `@mcp.tool(name="tableau_add_sort")`: `def _find_ws_datasource(root, ws, datasource_name=None)` and `def _find_column_in_ds(ds, field_name)`. `AddSortInput` stays.

Module docstring: `"""Shared helpers for finding and inserting elements in workbook XML."""`

Expected size: about 310 lines plus the header, under 600.

## HOW

`xml_helpers.py` imports:

```python
import re
from typing import Optional

from lxml import etree
```

`server.py`:

- Add `from tableau_local_mcp.xml_helpers import ...` with every moved name `server.py` still references. Expect all eight except possibly `_DS_ELEMENT_ORDER` / `_PREFIX_TO_DERIVATION`. Import those only if used outside the moved code.
- Remove any import the F401 measurement shows as newly unused (e.g. `re`, if no other use remains).
- `_TABLE_ELEMENT_ORDER` and `_insert_in_table_order` (Add Totals) stay in `server.py`; they move with their tool in a later split.
- The module-level `_resolve_field_ref` and the nested one in `tableau_modify_worksheet` stay too.
- Keep two blank lines between top-level statements where blocks were cut; the formatter normalises the rest.

If the new module would exceed 600 lines, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
create xml_helpers.py: header, docstring, imports, blocks 1-3 in order
server.py: delete the three blocks and the empty helpers banner
server.py: import still-used names from xml_helpers; drop newly unused imports
measure header codes; set xml_helpers.py / trim server.py header
format, run all done criteria, commit
```

## DATA

- `_find_datasource` → `(datasource element, caption or name)`; raises `ValueError` listing the available datasources
- `_insert_in_ds_order` → the new child element, inserted in DTD order
- `_resolve_field_full` → a dict with keys `qualified_ref`, `qualified_name`, `column_elem`, `internal_name`, `prefix`, `suffix`, `derivation`, `ci_type`, or `None`
- `_find_ws_datasource` → `(datasource element, internal name)`
- `_find_column_in_ds` → column element or `None`
- `_sanitize_field_name` → `"[Calculation_<safe>]"`

## TESTS

- Change: none. The existing field, calculated-field, worksheet and save tests in `tests/test_server.py` and `tests/test_round_trips.py` guard the move.
- Slow/integration: none
