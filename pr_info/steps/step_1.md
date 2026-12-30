# Step 1: naming rules in `docs/scope.md`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 1: extend rule 2 of
`docs/scope.md`, add the sections "Naming convention" and "Design rules", and add the pointer
to Scope in `docs/architecture/architecture.md`. Docs only. One commit.

## WHERE

- `docs/scope.md`
- `docs/architecture/architecture.md`

## WHAT

### `docs/scope.md`

1. **Rule 2** of "Rules for a new tool" — replace the second sentence, so the rule reads:

   > 2. The LLM can't do it safely with the existing tools. Every tool costs context in every
   >    session, so extend an existing tool as long as its job still fits in one sentence.

2. **New section "Naming convention"**, after "Rules for a new tool" and before "SQL queries".
   Write it as rules, not as a description of today: no "Today | New" table, no "so
   `tableau_apply_theme` becomes …". Content:

   ```markdown
   ## Naming convention

   These rules apply to new tools and parameters. Until #245, a new tool keeps the prefix
   `tableau_`, and an input that already exists elsewhere keeps today's name (`filepath`,
   `datasource_name`). Verbs and new words follow the convention at once.

   A tool is called `<verb>_<thing>`, without a prefix: clients already add the server name.

   **The thing** is Tableau's own English word, in lower case with underscores. Take the first
   match:

   1. the label on Tableau's screen
   2. the term in Tableau's online help
   3. the name in the XML, only if the first two have none

   Users ask in Tableau's words, and XML names can mislead: a set is stored as `group`, a
   calculated field as `column`. A word that means something else in Tableau is not used: a
   "theme" is a ready-made look in Tableau, so a tool that formats a whole workbook is not
   called a theme.

   **The verb** is one of these:

   | Verb | For |
   |---|---|
   | `list` | show many |
   | `describe` | show one in detail, or an overview |
   | `create` | a new workbook, worksheet or dashboard |
   | `add` | anything new inside them |
   | `modify` | every change, including renaming |
   | `remove` | delete |

   - Another verb only if none of these fits, for example `save`, `check` or `duplicate`.
   - `set` is not a verb, because a set is a thing in Tableau: `modify_tooltip`, not
     `set_tooltip`.

   **Parameters** use the same words:

   - the name of a thing is always `<thing>_name`, for example `worksheet_name`,
     `parameter_name`
   - a new name is always `new_name`; no other parameter starts with `new_`
   - no abbreviations, except `x`, `y`, `w`, `h` for shares of a dashboard (0 to 100,000);
     `width` and `height` are always pixels
   ```

   Do not use `modify_worksheet_title` as an example anywhere: that tool will never exist.

3. **New section "Design rules"**, right after "Naming convention":

   ```markdown
   ## Design rules

   - Removing needs a name. Removing all needs an explicit "all".
   - One job per tool: see rule 2 of "Rules for a new tool".
   ```

### `docs/architecture/architecture.md`

In "Rules", first bullet: `is named \`tableau_<verb>_<object>\`` becomes
`is named \`tableau_<verb>_<object>\` (words: see [Scope](../scope.md))`. The pattern itself
stays until #245.

## HOW

Plain Markdown edits with `edit_file`. Keep the file's existing style (sentences per line as in
the file, `|---|` tables).

## ALGORITHM

None.

## DATA

None.

## TESTS

- Test files: none (docs only).
- Slow or integration tests: none.
