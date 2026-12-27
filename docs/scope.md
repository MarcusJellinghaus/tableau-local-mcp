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
2. The LLM can't do it safely with the existing tools. Every tool costs context in every session, so extending a tool comes first.
3. Reading data serves a design decision. Example: "Which regions exist, so that the filter shows West and North?" is inside. "Which region grew most, and why?" is outside.

## SQL queries

`tableau_query_hyper` stays, but off by default: it goes beyond this scope and is
for users who switch it on themselves with `--allow-sql-queries`.
