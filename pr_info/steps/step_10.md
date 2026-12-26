# Step 10: Dashboards and actions

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 10
only: the new replies of the dashboard and action tools. The action id leaves the reply, and the
`<guid>` placeholder leaves the snapshot test. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_create_dashboard`, `tableau_modify_dashboard`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_add_dashboard_object`,
  `tableau_add_dashboard_filter`, `tableau_add_dashboard_container`, `tableau_set_dashboard_layout`,
  `tableau_set_dashboard_size`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: `tableau_build_layout_tree`
- `src/tableau_local_mcp/tools/actions.py`: `tableau_add_action`, `tableau_remove_action`
- `tests/schema_cases/test_reply_snapshot.py`: `_normalise` drops the GUID rule
- `tests/schema_cases/reply_cases_dashboards.py` (new), registered in `test_reply_snapshot.py`
- Tests asserting these replies: `tests/tools/test_dashboards.py`, `test_dashboard_layout.py`
  (576 lines), `test_dashboard_bounds.py` (587 lines), `test_dashboard_zones.py`,
  `test_dashboard_tree.py`, `test_dashboard_filter.py`, `test_dashboard_title.py`,
  `test_dashboard_sheet_zones.py`, `test_actions.py`, `test_action_refs.py` and others found by
  a search for the tool names. The files near 600 lines only shrink

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `create_dashboard` | `Created dashboard 'D2'.`, then the zone lines, then the notes | zone lines in the form from #99 (`dashboard_layout_xml`) |
| `build_layout_tree` | `Built layout of 'Dash'.`, then the zone lines, then the notes | same |
| `modify_dashboard` | `Modified dashboard 'Dash'. Added zone 6. Size fixed 800×900.` | new zone id, size, title and edge notes. A removed container: `Removed zone 3 and 2 zones inside it.` |
| `add_dashboard_object` | `Added text zone 6 to 'Dash'.` | zone id, note about a zone beyond the edge |
| `add_dashboard_filter` | `Added filter zone 7 to 'Dash'.` | zone id, edge note |
| `add_dashboard_container` | `Added container zone 8 to 'Dash'.` | zone id, edge note |
| `set_dashboard_layout` | `Changed zone 5 on 'Dash'.` | zone id (several zones can share a name), edge note |
| `set_dashboard_size` | `Set size of 'Dash' to fixed 1000×700.` | resulting size (one side may not have been sent) |
| `add_action` | `Added action 'A'.` | name. The id is dropped: no tool accepts it and it differs on every run |
| `remove_action` | `Removed action 'A'.` | none |

## HOW

- The zone lines come from the existing formatter in `dashboard_layout_xml.py`. The two zone-list
  tools build `"\n".join(part for part in (head, zone_lines, _reply("", *notes)) if part)`.
- The edge note and the title notes (#134, #138) keep their wording as full sentences.
- `_normalise` in the snapshot test no longer replaces 32 hex digits. If the snapshot still
  differs between two runs, write one line to `pr_info/.blocked.txt` naming the case and stop.
- `dashboards.py` (595 lines) and `dashboard_layout.py` shrink.

## ALGORITHM

```
modify_dashboard:
  notes = [f"Added zone {id}." for new zones] + [removed-container sentence] + [f"Size {mode} {w}×{h}." if size changed]
          + title notes + edge notes
  return _reply(f"Modified dashboard '{name}'.", *notes)
```

## DATA

`str`. The zone lines are those of `tableau_analyze_visuals` for the same dashboard.

## TESTS

- `tests/schema_cases/reply_cases_dashboards.py`, with `ReplyCase`s for:
  - a zone id from `add_dashboard_object`, with a `then` `tableau_set_dashboard_layout` on that
    id;
  - a zone id from `create_dashboard`'s zone lines, with a `then` on it;
  - the edge note;
  - the resulting size of `set_dashboard_size` when only the width is sent;
  - `modify_dashboard`'s new zone id, size and removed-container sentence;
  - the action name, with a `then` `tableau_remove_action` on it.
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change, and no `<guid>` is
  left.
- Slow or integration tests: none
