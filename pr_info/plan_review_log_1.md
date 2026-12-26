# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

Checks done; findings:

pr_info/steps/step_2.md:61 — medium — `COPY "public"."t" FROM '<csv>'` fails even without `external_file_blacklist`: `data.csv` has two text columns and `t` has one INTEGER column. So `"Error" in reply` and `"secret" not in reply` pass whether or not the engine layer works. For this case, assert the engine's refusal text instead ("inaccessible"), or use a CSV that matches the table.
pr_info/steps/step_4.md:21 — medium — The list of README places that present SQL queries leaves out two of them: the "How It Works" diagram label `SQL query` (README.md:270) and the tech-stack line "Tableau Hyper API — SQL queries on `.hyper` extract files" (README.md:323). The issue requires every such place to mention the flag.
pr_info/steps/step_3.md:68 — medium — The Expected item "the docstring of `tableau_list_hyper_tables` … no longer names it" has no test. The without-flag registration test can also assert that no registered tool's description contains `tableau_query_hyper`. Tool descriptions are not part of the snapshot.
pr_info/steps/step_2.md:42 — low — `pyproject.toml` raises the minimum to `tableauhyperapi>=0.0.27579` in step 2. The knowledge base (python.md) says to apply requirement changes during planning. The installed version is already 0.0.27579, so this has no practical effect, and the precondition check in step 2 is then redundant.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 61), fix the `COPY "public"."t" FROM '<csv>'` test case so it can only pass if the engine layer blocks the file. Either assert the engine's refusal text (e.g. "inaccessible") instead of a generic "Error", or use a CSV whose columns match table `t` (one INTEGER column). Without this, the test passes even when `external_file_blacklist` is missing.
- In pr_info/steps/step_4.md (around line 21), add the two missing README places to the list of SQL-query mentions that must name the flag: the 'How It Works' diagram label `SQL query` (README.md:270) and the tech-stack line 'Tableau Hyper API — SQL queries on `.hyper` extract files' (README.md:323).
- In pr_info/steps/step_3.md (around line 68), add a test for the Expected item that the `tableau_list_hyper_tables` docstring no longer names `tableau_query_hyper`. Extend the without-flag registration test to assert that no registered tool's description contains `tableau_query_hyper`.

**Changes**:

applied
applied
applied
applied
