# review-plan review log 1

## Round 1 — 2026-12-24

**Findings**:

`pr_info/steps/step_2.md:62` — medium — The `pip install .` probe copies only the 5 root files, so setuptools auto-discovery would already find `server.py` without the new setting. The probe therefore never shows that `py-modules = ["server"]` is needed. Fix: add a dummy root folder to the copy (e.g. `copy / "extra"` holding one `.py` file) so the probe fails on that line before the edit.

`pr_info/steps/step_2.md:45` — low — The ALGORITHM uses `tmp_path / "outside"` as the working directory for the import but never creates it, and `subprocess` raises when the cwd doesn't exist. Fix: add an `outside.mkdir()` line to the ALGORITHM.

`pr_info/steps/summary.md:46` — low — The plan has two one-line steps that edit the same file, and step 2 reruns the requirements test from step 1. One step with one probe and two tests would do the same work and need one less round of fresh environments and network installs (planning principle "merge tiny or intertwined steps").

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 62), make the `pip install .` probe fail when `py-modules = ["server"]` is missing: besides the 5 root files, also create a dummy root folder in the copy (e.g. `copy / "extra"` holding one `.py` file). With that folder present, setuptools auto-discovery fails before the edit, so the probe shows the setting is needed.
- In pr_info/steps/step_2.md (around line 45), add an `outside.mkdir()` step to the ALGORITHM before `tmp_path / "outside"` is used as the subprocess working directory.
- Merge the two one-line steps that edit the same file into one step: combine step_1.md and step_2.md into a single step with one probe and both tests, and don't run the requirements test twice. Update pr_info/steps/summary.md (around line 46) to list the merged step, and delete or renumber the leftover step file.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-24

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
