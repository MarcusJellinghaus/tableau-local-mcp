# Step 7: Docs and repository files

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_7.md`).
> Docs only; no new tests. One commit.

## WHERE and WHAT

- `src/tableau_local_mcp/tools/workbook.py`, docstring of `tableau_save_workbook`, add:
  - XML is written in Tableau's style, line endings as in the source file;
  - the content is checked before the file is replaced;
  - `.twbx` entries keep their metadata and the archive comment;
  - a save with nothing changed since the read writes nothing and makes no backup.
- `README.md`:
  - "TWBX Support": the `.twb` is read straight from the zip; on save only the `.twb` entry is replaced, and every entry keeps its order, timestamp, compression and attributes.
  - "Backup Safety" / "Backup by default": no backup and no write when nothing changed.
  - Project Structure: add `twb_writer.py  # Writes workbook XML in Tableau's style`.
- `docs/architecture/architecture.md`, Data flow:
  - the `.twb` of a `.twbx` is read with `ZipFile.read`, never extracted;
  - save order: changed on disk → nothing changed (no write, no backup) → read-only → `workbook_bytes` (indent copy, Tableau style, c14n2 content check) → temp file → second disk check → backup → `os.replace`;
  - `.twbx` entries are written with copies of the source `ZipInfo`s plus the archive comment;
  - Hyper logs and extracts live in one server temp folder, deleted on exit; a replaced extract is deleted at once.

  Replace the bullet "Archive entries are extracted only through the path `ZipFile.extract` returns" with: "Hyper extracts are extracted only through the path `ZipFile.extract` returns".
- `.gitattributes`: add `*.twbx binary` to the binary files section.
- `.claude/CLAUDE.md`: "Never commit workbooks or extracts: they may hold customer data and credentials. Exception: samples with dummy data under `tests/sample_workbooks/`."
- `tests/conftest.py` module docstring: workbooks are built per test because `*.twb(x)` is gitignored; the exception is the dummy-data samples under `tests/sample_workbooks/`.

## TESTS

None new. Slow or integration tests: none.
