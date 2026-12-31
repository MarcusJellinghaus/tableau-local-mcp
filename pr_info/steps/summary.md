# Summary: `modify_dashboard_item` changes text, link and colour (#263)

## Goal

`modify_dashboard_item` gets `text`, `url`, `font_size`, `font_color` and `background_color`.
The item keeps its place, size and every setting the call doesn't name. The full rules and
decisions are in issue #263; read it before any step.

## Design changes

- **New tool module `tools/dashboard_item_modify.py`.** `modify_dashboard_item` moves there
  from `tools/dashboard_items.py` (558 of 600 lines). Its content helpers live beside it, as
  only it uses them. No new layer and no `.importlinter` change (`tools.*`).
- **One table** says which inputs each item kind takes (`_zone_kind` words: `text`, `title`,
  `blank`, `image`, `web`). A kind not in the table takes none, so buttons, extensions and
  other unknown types need no special code. `_ITEM_INPUTS` is not reused.
- **Content changes edit the zone in place.** Nothing is removed and re-added. A title's font
  is written on the dashboard's `layout-options`, where the title text lives.
- **Kept text settings:** the run attributes identical on every run, line-break runs aside.
  All other attributes of the old runs are reported by their XML name.
- **Zone reader:** an image is named by its image address, not by its click link.

## Choices made here

- A title's text is changed with `modify_dashboard`, which resets font size and colour. That
  stays as it is; the refusal of `text` on a title says to set both again.
- The device layout note is shown for a title only when `background_color` changes, because
  its font is shared with the device layouts.
- `background_color='none'` removes only the `<format>`; an empty `<zone-style>` may stay.
- A few lines that set run fonts repeat code in other tool modules; they are not shared.

## Files

Created:

- `src/tableau_local_mcp/tools/dashboard_item_modify.py`
- `tests/tools/test_dashboard_item_modify.py`
- `tests/schema_cases/cases_item_content.py`

Modified:

- `src/tableau_local_mcp/tools/dashboard_items.py`
- `src/tableau_local_mcp/server.py`
- `src/tableau_local_mcp/dashboard_layout_xml.py`
- `docs/architecture/architecture.md` (591 of 600 lines: keep edits short)
- `docs/workbook-structure.md`, `README.md`
- `tests/LLM_TEST_PLAN.md`, `tests/llm_test_setups.py`
- `tests/schema_cases/all_cases.py`, `cases_dashboards.py`, `reply_cases_dashboards.py`
- `tests/tools/test_dashboard_*.py` that import `modify_dashboard_item`
- `tests/tools/test_dashboard_failures.py`, `tests/tools/test_dashboard_items.py`
- `tests/test_dashboard_layout_xml.py`, `tests/test_mcp_client.py`
- `tests/test_tool_failures.py`
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`, `tests/reply_snapshot.json`

## Steps

1. [Move `modify_dashboard_item` into its own module](step_1.md)
2. [`url` and `background_color`](step_2.md)
3. [`text`, `font_size`, `font_color`](step_3.md)
4. [Docs and LLM test cases](step_4.md)

## Open items for the owner

The list "Look in Tableau before the merge" in issue #263.
