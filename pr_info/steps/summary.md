# Summary: unsized image, web page or inner container in a dashboard column (#256)

## Problem

In a dashboard column with a legend, filter card, parameter control, text or title,
an unsized image, web page or inner container without a worksheet is written with
`is-fixed='true' fixed-size='<rest>'`. Tableau then squeezes the legend to about 32 px.
#250 fixed this for one blank only. Building a layout also wraps two neighbouring
unsized items (two blanks, a blank and a container) into an inner container with the
full height, which squeezes the legend again.

## The rule

It applies in a column (`vert`) with at least one unsized content child (`_is_content`)
and no unsized child that holds a worksheet — the same column test as #250:

| Unsized child | Written as |
|---|---|
| `image`, inner `horz` / `vert` without a worksheet | never `is-fixed` ("keeps its own height") |
| `blank`, `web` | the last one of the two kinds is free; earlier ones fixed at their share |
| everything else | as today |

Example: `[legend, image, container, blank, web]` → only the blank gets `is-fixed`.

## Architectural / design changes

- **New module `dashboard_boxes.py`** (pure move, no behaviour change): the box
  arithmetic `_child_boxes`, `_digits`, `_scale`, `_move_zone` leaves
  `dashboard_sizing.py` (581 of 600 lines) so the rule fits. It imports nothing from
  the project and sits in the lowest core layer of `.importlinter`, beside
  `dashboard_fits | dashboard_reference`. `dashboard_sizing` and `dashboard_build`
  import from it.
- **Planner (`_plan`)**, three small edits, no new function:
  - constant `_OWN_HEIGHT = ("image", "horz", "vert")`; inside the free branch,
    `own` = free children of these kinds when `content and not sheets`;
  - the child that fills the rest beside content is the last `blank` **or `web`**
    (constant `_FILLS = ("blank", "web")`) instead of the last blank;
  - `own` children keep their share in `extents` (the room for sized items inside a
    container; 853 instead of 900 px when building) but get no `fixed`; one list
    `shared` (free, not kept, not own) decides the "fixed at their share" note and
    `computed`, so no note claims a size that isn't written.
- **`_free_runs`**: returns no runs in such a column, so building no longer wraps
  neighbouring unsized items; building and adding give the same result.
- **`_is_free`**: an `image` or a `horz`/`vert` without a sheet in a column with
  unsized content and no free sheet (the `_plan` condition) is not "the child that
  fills the rest" (helper `_keeps_own_height`). Removing such a child no longer
  clears a sized worksheet's size; removing a blank or web page still does (#250
  behaviour), and so does removing an unfixed image or sheetless container from a
  column without unsized content, as today.
- Nested containers follow the rule at each level automatically: the builder plans
  every container, the add tools plan the parent of the new zone.
- Both paths share the planner: the layout tree (only inner containers; it has no
  image or web node) and the add tools (`tableau_add_dashboard_object`,
  `tableau_add_dashboard_container` via `_place_zone` → `_set_child_size` → `_plan`).
- Existing files are not repaired. `tableau_add_dashboard_object`'s text is untouched
  (#245 replaces that tool).

## Accepted limits (from the issue, plus one)

- An inner container holding a sized item plus an unsized blank, image or web page,
  and no item with its own height, can still cut the legend.
- Earlier blanks or web pages have a fixed share and can still squeeze long legends.
- A column whose legend sits only inside an inner container stays as today.
- Removing the last blank from `[sized sheet, legend, image, blank]` frees the sheet;
  the unfixed image then sits beside a free sheet.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/dashboard_boxes.py` | **new**: box arithmetic moved from `dashboard_sizing.py` |
| `src/tableau_local_mcp/dashboard_sizing.py` | box arithmetic out; `_OWN_HEIGHT`, `_FILLS`; `_plan`, `_free_runs`, `_is_free` with `_keeps_own_height` |
| `src/tableau_local_mcp/dashboard_build.py` | import `_child_boxes` from `dashboard_boxes`; docstring on wrapping free children |
| `src/tableau_local_mcp/tools/dashboard_tree.py` | `layout_tree` description: a container without a worksheet keeps its own height too |
| `.importlinter` | layer for `dashboard_boxes` |
| `tests/test_dashboard_sizing.py`, `tests/test_dashboard_sizing_xml.py` | imports follow the move; the `_child_boxes` and `_move_zone` tests leave |
| `tests/test_dashboard_boxes.py` | **new**: the moved symbols' tests |
| `tests/test_dashboard_sizing_blank.py` | new tests of the rule |
| `tests/description_snapshot.json` | regenerated |
| `README.md` | `tableau_build_layout_tree` sizing sentence |
| `docs/architecture/architecture.md` | new module, import arrows, the rule |

## Steps

1. Move the box arithmetic into `dashboard_boxes.py`.
2. Planner: images and sheetless inner containers keep their own height, a web page fills the rest like a blank.
3. Building: no inner container around neighbouring unsized items in such a column.
4. Removing an image or sheetless inner container keeps a worksheet's size.
5. Texts: layout-tree description, snapshot, README, architecture.

## Open items for the owner

- **Accept or ask for a fix:** removing the last blank from
  `[sized sheet, legend, image, blank]` frees the sheet (#250 behaviour) and leaves
  the unfixed image beside a free worksheet. That contradicts issue Expected 6,
  where an image beside an unsized worksheet is fixed, as today. The plan accepts
  it as a limit; the owner must accept it or ask for a fix.

## Look in Tableau before the merge (manual, not a step)

Built by the tools, one column each with a legend and: an image; a web page; an inner
container with a text; two neighbouring blanks; an inner row with two filter cards.
Every legend and filter entry shows.
