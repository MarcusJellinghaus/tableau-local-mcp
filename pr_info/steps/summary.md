# Summary: naming rules and an overview of the parts of a workbook (#244)

Part of epic #213. Documents plus one test that keeps the new page in step with the tools.
No tool changes: `tests/tool_snapshot.json`, `tests/description_snapshot.json` and
`TOOL_LIST_LIMIT` stay as they are.

## Goal

1. `docs/scope.md` gets the naming convention and the design rules of epic #213, written as
   rules that apply to new tools and parameters from now on. The existing names change in #245;
   until then one sentence keeps the old prefix and the old names of existing inputs.
2. A new page `docs/workbook-structure.md` explains the parts of a workbook (data source, field,
   parameter, worksheet, filter, dashboard, action), how they are stored in the `.twb`, and which
   tools find, read, create, change and delete each part. It is the draft at the end of issue
   #244, adapted, not rewritten. The README links to it.

## Architectural / design changes

- **Naming becomes a written rule.** `docs/scope.md` is the one place for the words of tools and
  parameters: `<verb>_<thing>`, Tableau's own words, six verbs, `<thing>_name`, `new_name`, no
  abbreviations. Rule 2 of "Rules for a new tool" now also says "one job per tool": extend an
  existing tool as long as its job still fits in one sentence. New design rule: removing needs
  a name, removing all needs an explicit "all".
- **Transition until #245:** a new tool keeps the prefix `tableau_`, and an input that already
  exists elsewhere keeps today's name (`filepath`, `datasource_name`). Verbs and new words follow
  the convention at once. `docs/architecture/architecture.md` keeps the pattern
  `tableau_<verb>_<object>` and points to Scope for the words.
- **One page for people and LLMs** on how a workbook is built (`docs/workbook-structure.md`).
  Its tool tables use today's names, without `tableau_`, in the fixed notation
  `tool(input, input?)`; a closing `…` means the tool has more inputs.
- **One new guard test** (`tests/test_workbook_structure.py`) reads the page and
  `tests/tool_snapshot.json`. For every call written `` `name(…)` `` on the page it checks: the
  tool `tableau_<name>` exists, every input exists, and `?` stands exactly at the optional
  inputs. The snapshot is itself guarded against the live tools (`tests/test_tool_snapshot.py`),
  so page → snapshot → tools stay in step, and #245 gets a failing test when it renames tools
  without updating the page. The test does not check that a call lists all inputs or that every
  tool is on the page (not required by the issue; KISS).

## Files

| File | Change | Step |
|---|---|---|
| `docs/scope.md` | modified: rule 2, new sections "Naming convention" and "Design rules" | 1 |
| `docs/architecture/architecture.md` | modified: "words: see Scope" at the naming rule | 1 |
| `tests/test_workbook_structure.py` | created: the guard test | 2 |
| `docs/workbook-structure.md` | created: the page, from the draft in issue #244 | 2 |
| `README.md` | modified: link next to Scope, `docs/` line of "Project Structure" | 3 |

No folders or modules are created; no file under `src/` changes.

## Steps

1. [step_1.md](./step_1.md): naming rules in `docs/scope.md`, pointer in the architecture doc.
2. [step_2.md](./step_2.md): guard test first, then `docs/workbook-structure.md`.
3. [step_3.md](./step_3.md): README links.
