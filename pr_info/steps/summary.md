# #267: Change groups and bins, create hierarchies

Existing groups and bins become changeable, and hierarchies can be created, changed and
removed. The issue text holds the decisions; where a step and the issue disagree, the issue
wins.

## Steps

| Step | Commit |
|---|---|
| [1](step_1.md) | Show hierarchies; fix the field/hierarchy name mix-up |
| [2](step_2.md) | `modify_hierarchy`, two refusals, clean-up on field removal |
| [3](step_3.md) | `modify_group`: rename and remove labels; show "Other" |
| [4](step_4.md) | `modify_group`: move and remove members |
| [5](step_5.md) | `modify_field(bin_size=…)` |

## Design

- **No separate check pass.** `_parse_workbook_for_edit` returns a copy that is stored only
  on success. A tool may change the tree and raise `ToolFailure` at any point; the workbook
  stays unchanged.
- **One label map.** A group call edits the `<bin>` elements in place and ends with
  `{old label: new label | None}`. Everything outside the group is updated from that map.
  An emptied label is just `None`, so it needs no handling of its own.
- **One finder.** `value_places.py` finds every place that names a value of a field. Groups
  rewrite those places; bins only list them in the reply.
- **Copies** of a group definition get a copy of the edited `<calculation>` and `<aliases>`.
- **Shared filters** need no code: every filter on the field is rewritten the same way.
- **One hierarchy module**, `hierarchy_xml.py`, used by the tools, field removal and the
  readers. One function removes an emptied hierarchy.
- **No new tool module.** `modify_group` joins `tools/groups_bins.py`, `modify_hierarchy`
  joins `tools/field_organization.py`.

### Layers (`.importlinter`)

- `hierarchy_xml`: the layer of `field_lookup` (imports `xml_order`, `formula_text`).
- `value_places`: a new layer of its own between `field_removal` and
  `action_describe | field_uses`, so `field_removal` can import it.

## Choices where the issue is silent

- Rename and move in one call: moving into the **new** name is allowed, into the old name
  refused.
- A member moved in a group with "Other" that was in no bin is reported as "was in no group
  (shown under Other)".
- `field_names=[]` for an unknown hierarchy is refused, naming the existing ones.

## Files

**Create**

- `src/tableau_local_mcp/hierarchy_xml.py`
- `src/tableau_local_mcp/value_places.py`
- `tests/test_hierarchy_xml.py`, `tests/test_value_places.py`
- `tests/tools/test_hierarchies.py`, `tests/tools/test_modify_group.py`,
  `tests/tools/test_bin_size.py`

**Modify**

- `src/tableau_local_mcp/`: `tools/field_organization.py`, `tools/field_properties.py`,
  `tools/groups_bins.py`, `tools/workbook.py`, `describe/field_parts.py`,
  `describe/markdown.py`, `field_removal.py`
- `.importlinter`, `README.md`, `docs/architecture/architecture.md`,
  `docs/workbook-structure.md`
- `tests/`: `schema_cases/cases_*.py`, `schema_cases/reply_cases_*.py`, the three snapshot
  JSON files, `test_mcp_client.py`, `test_server.py`, `test_failed_calls.py`,
  `test_project_dir.py`, `LLM_TEST_PLAN.md`, `llm_test_setups.py`, and the existing tests of
  describe, field removal and field organisation

## Rules for every step

- Every new modifying call gets a schema case and a reply case (with its reply snapshot
  line), and a `test_failed_calls.py` case for a new tool.
- Snapshots are rewritten by running their test with `env_vars`
  `UPDATE_TOOL_SNAPSHOT=1` or `UPDATE_REPLY_SNAPSHOT=1`, reviewing, then running without.
- `TOOL_LIST_LIMIT` is raised only if its test fails (the tools add about 2,500 characters).
- `docs/architecture/architecture.md` has 593 of 600 lines. Keep additions short; if it
  passes 600, add it to `.large-files-allowlist`.
- New LLM test cases: check `tests/test_llm_test_run.py` for what a case with a setup needs.

## Open items for the owner

- The "Look in Tableau before the merge" list of the issue.
- Risk for "Does a bin of 0.25 work?": `add_bin` always writes `datatype='integer'` and
  `decimals='0'`. This plan does not change that.
