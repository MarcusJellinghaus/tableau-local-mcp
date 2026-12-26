# Step 4 — README and architecture document

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #71 (Expected: README and architecture items), then
> implement `pr_info/steps/step_4.md`. Documentation only. One commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`

## WHAT / HOW

`README.md`:

- Tool count, five places: badge (`Tools-79%20(%2B1%20opt--in)` or similar shields text), "All 80
  tools work ...", "an extensive set of 80 tools", "Full Tool List (80 tools)", project tree
  `tools/  # 80 tools ...`. Each reads 79 tools, plus `tableau_query_hyper` with
  `--allow-sql-queries`.
- Every place that presents SQL queries mentions the flag: "What It Does" (Query bullet), the
  "Hyper Data Query" category row, the `tableau_query_hyper` entry in the tool list, the "Query
  extract data" usage example, "How It Works" (Hyper Queries bullet and the `SQL query` label in
  its diagram), and the tech-stack line "Tableau Hyper API — SQL queries on `.hyper` extract
  files".
- Configuration: a short paragraph and an `args` example with `--allow-sql-queries`. It states the
  rules (one SELECT or WITH; no `external`, no `U&` escape; Hyper also blocks files outside the
  query copy's folder) and that the SQL check is not a complete sandbox, so the flag stays off
  unless needed.

`docs/architecture/architecture.md`:

- "The server has 80 tools" → 79 tools, plus `tableau_query_hyper` with `--allow-sql-queries`.
- Registration: tools register on import, except `tableau_query_hyper`, which `main()` adds
  through `enable_query_tool()` when the flag is set. `server.py` holds the registration import and
  `main()`, which also registers that one tool.
- `state.py` bullet: project folder, whether SQL queries are enabled (`allow_sql_queries`), and
  caches.
- Data flow, Hyper bullet: a query is checked by `_check_sql` first, then runs on a temp copy in a
  Hyper process started with `external_file_blacklist="*"` and `database_dir_whitelist=<copy's folder>`.

## ALGORITHM

None.

## DATA

None.

## TESTS

None (documentation only). Slow or integration tests: none.
