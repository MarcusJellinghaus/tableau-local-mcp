# Step 2 — README and architecture doc describe the atomic save

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`: update the README and
> the architecture doc to match the save behaviour from step 1. Documentation only, one commit.
> Precondition: step 1 is committed (`_save_workbook_to_disk` exists in
> `src/tableau_local_mcp/workbook_io.py`). If it is not, write one line to `pr_info/.blocked.txt`
> and stop.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`

## WHAT

`README.md`. The places named in the issue:

- **Features list, "Save with automatic backup creation."** →
  `- **Save** atomically, with automatic backup creation.`
- **"Backup Safety"** → a save writes a complete temp file next to the workbook and replaces the
  workbook with it, so the file is either the old or the new version. A timestamped `.bak` is made
  first, and an existing backup is never overwritten.
- **"Save workflow"** → add: if a save fails, the file on disk is unchanged and the edits stay in
  memory, so the save can be repeated. The one exception: if the workbook changed on disk since it
  was read, the save is refused and the edits are discarded.
- **"Backup by default"** → a `.bak` is created before the workbook is replaced. If the replace
  fails, that backup is deleted again. Disable with `create_backup: false`.
- New bullets in "Important Notes":
  - **Windows: workbook open elsewhere**: a save can fail while another program has the workbook
    open, depending on how that program opens the file. The edits stay in memory: close the program
    and save again.
  - **Windows: file permissions**: permissions set on a single workbook are reset on save to the
    ones inherited from its folder.

The README must still not mention `output_path`.

`docs/architecture/architecture.md`, "Data flow": replace the `tableau_save_workbook` bullet with:

- `tableau_save_workbook` writes through `_save_workbook_to_disk` (`workbook_io.py`), atomically. It
  checks that the file is unchanged on disk and writable, then builds the complete file as a temp
  file in the workbook's folder (`fsync`, original file mode). It checks the disk again, makes the
  optional `.bak` (never overwriting one), then calls `os.replace`, and only then drops the cache
  entry.
- Only a failed disk check discards the edits; every other failure keeps them.
- For a `.twbx` (a ZIP) it rebuilds the archive from the source workbook, replaces the `.twb` entry
  it read and copies all other entries unchanged.

Drop "the output keeps the workbook's extension".

## HOW

Text edits only; keep the surrounding style (bold lead-in, one bullet per point). No code changes.

## ALGORITHM

none

## DATA

none

## TESTS

None to write. No test reads these files; the full suite must still pass. Slow / integration
tests: none.
