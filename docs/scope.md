# Scope

This server lets an AI assistant design Tableau dashboards the way a person does in Tableau: create sheets and charts, add calculated fields, arrange dashboards, and connect them with filters and actions. It works on local workbook files, explains what is in them, and protects them with checks and backups. It looks at the data as far as the design needs it, for example to see which values a filter offers.

## Inside and outside

| Inside | Outside |
|---|---|
| Design: sheets, charts, dashboards, layout, filters, actions, formats | Data analysis: statistics, ad-hoc questions about the data |
| Fields that a design needs: calculated fields, parameters, sets, groups | Changing, cleaning or loading data; refreshing extracts |
| Understand a workbook: what is in it, what uses what, is it healthy | Rendering images or PDFs |
| Look at the data for the design: columns and types, a few rows, the values of a filter, the range of a date | Publishing, users and permissions on Tableau Server |
| Protection: project folder, backup, checks | Taste: which chart is best, company style. The LLM and the user decide that |

Creating a workbook from a CSV file writes its first extract; refreshing extracts stays outside.

## Rules for a new tool

1. A person would do it in Tableau's design view, or it protects or explains the workbook.
2. The LLM can't do it safely with the existing tools. Every tool costs context in every session, so extend an existing tool as long as its job still fits in one sentence.
3. Reading data serves a design decision. Example: "Which regions exist, so that the filter shows West and North?" is inside. "Which region grew most, and why?" is outside.

## Naming convention

These rules apply to new tools and parameters. Until #245, a new tool keeps the prefix `tableau_`, and an input that already exists elsewhere keeps today's name (`filepath`, `datasource_name`). Verbs and new words follow the convention at once.

A tool is called `<verb>_<thing>`, without a prefix: clients already add the server name.

**The thing** is Tableau's own English word, in lower case with underscores. Take the first match:

1. the label on Tableau's screen
2. the term in Tableau's online help
3. the name in the XML, only if the first two have none

Users ask in Tableau's words, and XML names can mislead: a set is stored as `group`, a calculated field as `column`. A word that means something else in Tableau is not used: a "theme" is a ready-made look in Tableau, so a tool that formats a whole workbook is not called a theme.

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
- `set` is not a verb, because a set is a thing in Tableau: `modify_tooltip`, not `set_tooltip`.

**Parameters** use the same words:

- the name of a thing is always `<thing>_name`, for example `worksheet_name`, `parameter_name`
- a new name is always `new_name`; no other parameter starts with `new_`
- no abbreviations, except `x`, `y`, `w`, `h` for shares of a dashboard (0 to 100,000); `width` and `height` are always pixels

## Design rules

- Removing needs a name. Removing all needs an explicit "all".
- One job per tool: see rule 2 of "Rules for a new tool".

## SQL queries

`tableau_query_hyper` stays, but off by default: it goes beyond this scope and is
for users who switch it on themselves with `--allow-sql-queries`.
