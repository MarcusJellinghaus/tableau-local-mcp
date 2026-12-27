# Step 8: resizing a dashboard notes that pixel sizes stay

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 6), then implement this step
(`pr_info/steps/step_8.md`) only. Write the tests first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_resize_note`
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_modify_dashboard` (`new_width` /
  `new_height`)
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `tableau_set_dashboard_size`
- `docs/architecture/architecture.md`: import rule `dashboard_sizing` → `xml_order`, `replies`
- Tests: new cases in `tests/tools/test_dashboard_container_sizes.py`

## WHAT

```python
def _resize_note(db: etree._Element) -> str
```

## HOW

- Counts the zones of the dashboard (own zones and device layouts) with `is-fixed` true/1 and a
  `fixed-size`.
- `tableau_modify_dashboard` adds the note to its reply when it resized; `tableau_set_dashboard_size`
  adds it for every mode.

## ALGORITHM

```
n = number of zones in db.iter("zone") with is-fixed in ("true", "1") and a fixed-size
return "" if n == 0 else f"{_count(n, 'zone')} keep their fixed size in pixels."
```

(`_count` comes from `replies.py`, which sits in a lower layer, so `.importlinter` already
allows it.) This step also updates the documented import rule: the `dashboard_sizing.py`
bullet in `summary.md` ("imports only `xml_order`") and the rule in
`docs/architecture/architecture.md` from step 1 become `dashboard_sizing` → `xml_order`,
`replies`.

## DATA

One sentence or "".

## TESTS

- resize a dashboard with a `200px` child → note; without fixed children → reply unchanged
- `tableau_set_dashboard_size` to automatic with a fixed child → note

Slow or integration tests: `tests/schema_cases/` (reply snapshot, unchanged for the existing
cases).
