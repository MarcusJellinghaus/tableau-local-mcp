# Step 1: Baseline probe, then clean `models_common.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> First create the scratch probe and its baselines exactly as described under TESTS,
> before touching any source file. Then clean `src/tableau_local_mcp/models_common.py`
> as described below. Behaviour and client-visible text stay unchanged. Produce exactly
> one commit; among source files it holds only `models_common.py`. The
> `pr_info/TASK_TRACKER.md` checkbox update is exempt and goes into the same commit.

## Precondition

`src/` has no uncommitted changes (`git status`). Otherwise the baseline would not be the
"before" state: write one line to `pr_info/.blocked.txt` and stop.

## TESTS (first)

Create `.scratch/test_probe_30.py` (never committed). Two tests, each comparing against
its own baseline file so parallel workers don't race:

```python
"""Before/after probe for #30: list_tools() dump and the three xml_helpers results."""

import asyncio, json
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import app, server  # noqa: F401  # registers all tools
from tableau_local_mcp.xml_helpers import (
    _find_column_in_ds, _find_ws_datasource, _resolve_field_full,
)

HERE = Path(__file__).parent

def _check(name: str, data: Any) -> None:
    path = HERE / f"probe_30_{name}.json"
    text = json.dumps(data, indent=2, sort_keys=True, default=str)
    if not path.exists():
        path.write_text(text, encoding="utf-8")
        pytest.skip(f"baseline written: {path.name}")
    assert text == path.read_text(encoding="utf-8")

def test_list_tools_dump() -> None:
    tools = sorted(asyncio.run(app.mcp.list_tools()), key=lambda t: t.name)
    _check("tools", [t.model_dump(mode="json") for t in tools])

def test_helpers() -> None:
    ...  # see ALGORITHM
```

`test_helpers` ALGORITHM:

```
roots = {"main": MAIN_XML, "single": one datasource "only" + worksheet "Empty",
         "none": "<workbook><datasources/><worksheets><worksheet name='Empty'/></worksheets></workbook>"}
for each root, for each worksheet, for ds_name in (None, "Sales", "federated.a", "nope"):
    out[...] = rec(lambda: _find_ws_datasource(root, ws, ds_name))
for each field in FIELDS: out[...] = rec(_find_column_in_ds(ds_a, field)), rec(_resolve_field_full(field, ds_a, "federated.a"))
_check("helpers", out)
```

`MAIN_XML`: a `<workbook>` with `<datasources>` holding
- `Parameters` (one column),
- `federated.a` caption `Sales`: columns `Region` (dimension, nominal, caption),
  `Order Date` (dimension, ordinal, no caption), `Profit` (measure),
  `Calc_1` caption `Ratio` (measure with `<calculation/>`),
  `Cust (Custom SQL Query)` (dimension), `NoRole` (no role), and `Nested` (dimension)
  inside a `<folder>` child, so only `.//column` finds it,
- `federated.b` caption `Targets`: one measure column;

and `<worksheets>` with `Dep` (`<datasource-dependencies datasource='federated.b'/>`),
`Rows` (`<table><rows>[federated.a].[none:Region:nk]</rows><cols/></table>`),
`Both` (two `<datasource-dependencies>`, one for `federated.a` and one for `federated.b`,
so `_find_ws_datasource` takes the `len(ws_ds_names) > 1` branch and picks by column
count), `Empty`.

`FIELDS`: `Region`, `Order Date`, `Profit`, `Ratio`, `Calc_1`, `Cust`, `NoRole`, `Nested`,
`qr:Order Date:ok`, `[Profit]`, `""`, `missing`.

DATA, `rec(fn)` → JSON-able value:
- `etree._Element` → `elem.getroottree().getpath(elem)`
- tuple → list, dict → dict with element values converted
- exception → `"<TypeName>: <message>"`

Run order:
1. Run the probe (`-p no:cacheprovider .scratch/test_probe_30.py`): both tests skip with
   "baseline written". Run it again: both pass.
2. Run the full test suite and write the passed count to `.scratch/probe_30_test_count.txt`.

Slow / integration tests exercising this step: none.

## WHERE

`src/tableau_local_mcp/models_common.py`

## WHAT

- Delete the header line `# ruff: noqa: D102, UP045`.
- `datasource_name: Optional[str]` → `datasource_name: str | None`; remove
  `from typing import Optional`.
- Both `validate_filepath(cls, v: str) -> str` methods get a short docstring (D102); a
  one-line docstring would trigger DOC201/DOC501:
  ```python
  """Check that the path names a workbook file.

  Returns:
      The path, unchanged.

  Raises:
      ValueError: If the path does not end in .twb or .twbx.
  """
  ```
- Don't rename the methods. Don't touch the class docstrings or `Field` descriptions.

## HOW

No integration change; decorators and imports stay. The `X | None` field must produce
the same JSON schema; the probe's `list_tools` test proves it.

## ALGORITHM

None (annotation and docstring edits only).

## DATA

Unchanged.

## Done when

- The module's checks are green without the header line.
- Probe and `tests/test_tool_snapshot.py` pass.
- Formatter run, then one commit with `models_common.py` as its only source file (plus
  the `pr_info/TASK_TRACKER.md` checkbox update).
