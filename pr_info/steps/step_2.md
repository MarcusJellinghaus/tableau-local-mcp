# Step 2 — Legends and parameter controls keep their own height in a column (decision 16)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` with TDD.
> Write the failing test first, then the one-line change, then commit once.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`
- new test file `tests/tools/test_dashboard_own_height.py`

## WHAT

```python
_TEXT_LIKE = (
    "text", "title", "filter", "parameter", "color-legend", "size-legend", "shape-legend"
)
```

The entries are the words `_zone_kind` returns (`parameter`, not `paramctrl`).

## HOW

- `_is_content`, `_is_free_child`, `_is_free`, `_plan` and `_free_runs` all read
  `_TEXT_LIKE`, so `tableau_set_dashboard_layout`, `_remove_zones` and the later add tools
  get the fix with no other change.
- Update the docstring of `_is_content`: a headline, title, filter, parameter control or
  legend.
- Update the `dashboard_sizing.py` entry in `docs/architecture/architecture.md` if it names
  the content kinds.

## ALGORITHM

```
child is content  <=>  direction == "vert" and kind in _TEXT_LIKE and no size
```

## DATA

Unchanged.

## TESTS

`tests/tools/test_dashboard_own_height.py` (new):

- Setup: a dashboard whose `vert` container holds Sheet 1, a `color` legend zone
  (`type-v2='color'`, `name='Sheet 1'`) and Sheet 2. Insert the legend into the cached tree
  the way `_title_zone_on_phone_only` in `tests/tools/test_dashboard_title.py` does, or
  write the XML with the `write_twb` fixture.
- `tableau_set_dashboard_layout` with `h` on Sheet 1:
  - The legend gets no `is-fixed`/`fixed-size`.
  - Sheet 2 is the child that fills the rest.
  - Sheet 1 is fixed.
- The same for a `paramctrl` zone instead of the legend (parametrize over
  `color`, `size`, `shape`, `paramctrl`).
- Schema and checker clean (see `_clean` in `tests/tools/test_dashboard_container_sizes.py`).
- `tests/reply_snapshot.json`: if the new sizing of legend or `paramctrl` zones changes a
  snapshotted reply, regenerate it (`UPDATE_REPLY_SNAPSHOT=1`), review the diff, and rerun
  without the variable.

Slow or integration tests: none.
