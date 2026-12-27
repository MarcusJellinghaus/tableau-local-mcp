# Step 7: Docs

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_7.md`) only.
Steps 1 to 6 are done. Docs only. One commit.

## WHERE

- Modified: `docs/architecture/architecture.md`
- Modified: `README.md`
- Modified: `tests/sample_workbooks/basic/README.md`

## WHAT

`docs/architecture/architecture.md`:

- Module list:
  - `fingerprints.py`: finds and removes the 8 root attributes and the manifest entry, plain or prefixed; imports nothing from the package.
  - `fingerprint_command.py`: the command `tableau-local-mcp fingerprint check|strip <files>`.
  - `workbook_io.py`: add `find_fingerprints` / `strip_fingerprints`.
- Imports paragraph:
  - `workbook_io` → `fingerprints`;
  - `fingerprint_command` → `workbook_io`;
  - `fingerprints` sits in the lowest layer beside `formula_text` and `checks`. `checks` therefore can't use it, and `check` doesn't report fingerprints.
- Save order: after step 3 (read-only), a new step: "a deep copy of the tree loses its fingerprint (`remove_fingerprints`); the cached tree keeps it". Then mention `_write_temp` as the step shared with `strip_fingerprints`.
- Rules:
  - "Only `tableau_save_workbook` changes a user's workbook on disk; …" gets `fingerprint strip` as its exception.
  - "Commands such as `check` have no `--project-dir` and read any path given" gets "`fingerprint strip` also writes it".
- One sentence: `fingerprint strip` on a file that a running server holds with unsaved edits changes the file's stamp, so the server refuses the next save and discards those edits.

`README.md`:

- A new section after "Check workbooks from the command line", "Remove Tableau's fingerprint":
  - what the fingerprint is;
  - that Tableau adds it again on every save;
  - `fingerprint check` / `fingerprint strip` with an example;
  - the exit codes;
  - no `.bak`;
  - `tableau_save_workbook` strips it on every save that writes;
  - a save without edits writes nothing, so use `strip`;
  - for a damaged zip or XML, `fingerprint check` exits 2 while `check` exits 1;
  - the note about a running server with unsaved edits.
- The three existing statements:
  - line "The server opens and writes files only inside the `--project-dir` folder … The `check` command reads any path …": add that `fingerprint` reads and `fingerprint strip` writes any path given;
  - the same under "Paths inside the project folder";
  - project tree: `__main__.py  # Entry point: runs a command (check, fingerprint) or the server`, plus lines for `fingerprints.py` and `fingerprint_command.py` if the tree lists flat modules.

`tests/sample_workbooks/basic/README.md`, the Note: replace "removed … Strip them again after re-saving in Tableau" with "has no Tableau fingerprint; after re-saving in Tableau, run `tableau-local-mcp fingerprint strip tests/sample_workbooks/basic/demo.twbx` (CI checks it)".

## HOW

Keep the existing wording style. Don't change the tool count (83).

## ALGORITHM

none

## DATA

none

## TESTS

None to write. The existing tests that read the README or the architecture file, if any, must still pass.

Slow or integration tests: none.
