# Tableau workbook schemas

Official XSD files for the `.twb` format. The workbook checker in `checks/` validates against them, and the tests use them to check the XML that the tools write. They are part of the package for the checker.

## Source

| | |
|---|---|
| Repository | <https://github.com/tableau/tableau-document-schemas> |
| Commit | `40ed4ca1a86996d6e57af1cdb95145e8696bab3c` |
| Downloaded | 2026-12-25 |
| License | Apache License 2.0, Copyright (c) 2024 Salesforce, Inc. ([`tableau/LICENSE.txt`](tableau/LICENSE.txt)) |

| File in `tableau/` | Path in the repository | SHA-256 |
|---|---|---|
| `twb_2026.1.0.xsd` | `schemas/2026_1/` | `b3ea84e21f051e07b98f071128f249d484b8dc16482e0d69222b4ecb01d532f1` |
| `twb_2026.2.0.xsd` | `schemas/2026_2/` | `7f5110039d70d395e78a3782445c31036663489cea1ab8960d85e84c27d3b772` |
| `twb_2026.3.0.xsd` | `schemas/2026_3/` | `0cc55a5aafc229be6e380fc664881b7f05b625b88c94a9b7265aa5c4a5be69b9` |

**Don't edit the files in `tableau/`.** The Apache license requires a notice in every changed file, and `LICENSE.txt` must stay next to them. The rest of this project is under the MIT license.

## Own files

Tableau's XSD imports two schemas without saying where they are, so it doesn't load on its own:

- `user.xsd`: stand-in for Tableau's unpublished `user` namespace. It accepts every `user:*` attribute.
- `xml.xsd`: declares `xml:base`.

Set the `schemaLocation` of the two imports in memory before loading. The `schema_errors` fixture in `tests/conftest.py` shows how.

## Limits

- **Syntax only.** A valid workbook can still fail to open in Tableau. Formulas, connection attributes and references to names, e.g. of a worksheet, are not checked.
- **Unknown attributes** can pass: some elements, e.g. dashboard zones, accept any.
- **Version:** the `version` of the workbook must match the schema: `26.1` belongs to `twb_2026.1.0.xsd`. There are no schemas for versions before 2026.1.
- **Format 18.1:** the schemas don't show which attributes and elements an 18.1 workbook accepts: Tableau refuses an 18.1 file using a 26.x name its `<document-format-change-manifest>` doesn't declare. Example, confirmed in Tableau: `<computed-sort>`, `<natural-sort>` and `<manual-sort>` need `<SortTagCleanup />`; with the entry the file opens, and the old `<sort>` is refused. Likewise `period-type-v2` on a filter needs `<ISO8601PeriodTypes />`; without the entry Tableau opens the older `period-type`. `<simple-id>` on worksheets and dashboards needs `<SheetIdentifierTracking />`, on windows `<WindowsPersistSimpleIdentifiers />`; each entry works alone, and a file without the entries and without any `<simple-id>` opens, although the schema requires the id on worksheets and dashboards. `<mark class='Heatmap'/>` (Density) needs `<Heatmap />`; it has no older form, so the tools add the entry, as Tableau's own save does. The bundled XSDs accept any manifest content, so they can't catch this.
- **Workbooks saved by Tableau** can contain names with a `_.fcp.<Feature>.<true|false>...` prefix, which fail validation. Remove everything marked `false` and strip the prefix from everything marked `true` first; Tableau's README describes the steps. The workbook checker (`tableau_local_mcp.checks`) does this itself, on a copy, before every check.
- **No `.twbx`:** validate the `.twb` inside it.

## Update

1. Copy the new XSD and `LICENSE.txt` from the repository without changes.
2. Update the commit, date and checksums above.
3. Add the file to `.large-files-allowlist`.
