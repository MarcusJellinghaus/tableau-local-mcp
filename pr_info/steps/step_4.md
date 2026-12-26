# Step 4 — Refusal message names path, reason and folder once each

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` of issue #103.
> Change the test first and see it fail, then implement `_check_path`. `normalize_path` stays the
> only path check; `_check_path` only picks the reason in its `except` branch. One commit for the
> step.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`, `_check_path`
- `tests/test_project_dir.py`, `_assert_refused` and `test_refusals`

## WHAT

```python
def _check_path(filepath: str) -> str:
    """Resolve a path from the caller to its one cache key, inside the project folder.

    Relative paths count from the project folder.

    Returns:
        The str of the resolved path.

    Raises:
        ValueError: If no project folder is set, or the path is refused (`..`, outside or a
            link leading outside, or it can't be resolved); the message names the path, the
            reason and the project folder once each.
    """
```

## HOW

- Add `from pathlib import Path` to `workbook_io.py`.
- The `normalize_path(os.path.expanduser(filepath), project_dir)` call stays as it is, and so does
  the "No project folder is set" message.
- The library's message is no longer part of the refusal; it stays only as `from e`.

## ALGORITHM

```python
try:
    return str(normalize_path(os.path.expanduser(filepath), project_dir))
except (ValueError, OSError) as e:
    if ".." in Path(filepath).parts:
        reason = "'..' is not allowed"
    elif isinstance(e, OSError) or "\0" in filepath:
        reason = "it can't be resolved"
    else:
        reason = "it lies outside, or a link leads outside"
    raise ValueError(
        f"Path '{filepath}' refused: {reason}. "
        f"Use a path relative to the project folder '{project_dir}'."
    ) from e
```

## DATA

The refusal, as `ValueError` text that the tools put into their `Error ...` replies:
`Path '<as given>' refused: <reason>. Use a path relative to the project folder '<folder>'.`

## TESTS

`tests/test_project_dir.py`:

- `_assert_refused(reply: str, path: str, reason: str) -> None` checks the wording, not the
  `Error` prefix (#88 turns the reply into a raised failure):
  ```python
  assert f"Path '{path}' refused: {reason}. " in reply, reply
  assert reply.count(path) == 1, reply
  assert reply.count(str(state.context.project_dir)) == 1, reply
  ```
- `test_refusals`: `which` becomes `["absolute", "dotdot", "link", "nul"]`, for each of the three
  existing tools:
  | `which` | path | reason |
  |---|---|---|
  | `absolute` | `str(outside)` | `it lies outside, or a link leads outside` |
  | `dotdot` | `sub/../sales.twb` / `sub/../credit.hyper` | `'..' is not allowed` |
  | `link` | `f"link{ext}"`: relative, the link is created at `tmp_path / f"link{ext}"` with `_link` (skipped where links can't be created) | `it lies outside, or a link leads outside` |
  | `nul` | `f"bad\0{ext}"` | `it can't be resolved` |
- `test_all_tools_with_a_filepath_refuse_outside_paths` and `test_no_project_folder` stay unchanged.

After the implementation, a scratch probe `.scratch/test_probe_103_paths.py` checks two inputs that
get no permanent test. It sets `state.context.project_dir` to its `tmp_path` and calls `_check_path`:

- `~/x.twb` → the "outside" reason, and the expanded path `os.path.expanduser("~/x.twb")` is not
  in the message (the home folder itself may be: on Windows `tmp_path` lies under it);
- on Windows, `<unused drive letter>:/x.twb` (a letter where `os.path.exists(f"{letter}:\\")` is
  false) → the "outside" reason.

If either input doesn't get `it lies outside, or a link leads outside`, write one line to
`pr_info/.blocked.txt` and stop. Delete the probe file when done.

Slow or integration tests: none.
