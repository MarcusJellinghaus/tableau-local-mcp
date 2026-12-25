# Summary: Type and lint clean-up 5 — encodings and formatting (#34)

## Goal

Remove the legacy checker header lines (`# mypy: ignore-errors`, `# ruff: noqa: …`,
`# pylint: disable=…`) from five tool modules and fix every finding, so the modules pass
mypy (strict), ruff and pylint without exceptions. Behaviour stays unchanged. Shared rules: epic #9
("Clean-up rules").

## Architectural / design changes

There is no architectural change: no new modules, no moved code, no new tools, no change to signatures or schemas.
The code-level design changes are:

- **Tool annotations as typed objects.** `annotations={...}` dicts in `@mcp.tool(...)` become
  `ToolAnnotations(...)` from `mcp.types` with the same values. This is the same pattern as the
  modules already cleaned (e.g. `tools/sets.py`).
- **Modern type syntax.** `Optional[X]` → `X | None`, `List[X]` → `list[X]`; `typing` imports
  are removed where they are no longer needed.
- **Typed nested helpers.** The nested helpers in `formatting.py` get annotations
  (`value: str`, because every caller passes a string), so mypy checks their callers.
- **Closure binding in `tableau_apply_theme`.** The nested `_get_rule` binds the loop variable
  as a default argument (`style: etree._Element = style`) instead of capturing it late.
- **`None` guards on `getparent()`.** These are added in `tableau_remove_reference_line` and `tableau_set_tooltip`
  with `is not None`, not `assert`, because `assert` triggers `S101`.
- **`dict[Any, Any]`, not `dict[str, Any]`, for `tooltip_lines`.** The model sets
  `str_strip_whitespace=True`, so with `str` keys pydantic would strip the keys. The JSON schema
  is identical either way.
- **Docstrings.** There are three kinds:
  - model docstrings (client-visible)
  - one-line docstrings with a `Returns:` section for tools that have `description=` (not client-visible)
  - `Returns:`/`Raises:` docstrings on `validate_filepath` (not client-visible)

No inline suppressions, file-level exceptions or `pyproject.toml` entries are added.

## Files

Modified, one commit per module:

| Step | File |
|---|---|
| 1 | `src/tableau_local_mcp/tools/encodings.py` |
| 2 | `src/tableau_local_mcp/tools/formatting.py` |
| 3 | `src/tableau_local_mcp/tools/themes.py` |
| 4 | `src/tableau_local_mcp/tools/annotations.py` |
| 5 | `src/tableau_local_mcp/tools/tooltips.py` |

Created, not committed (`.scratch/` is gitignored), deleted in step 5:

- `.scratch/test_probe_issue34.py`: the before/after probe.
- `.scratch/issue34_baseline.json`: probe baseline, written from the unchanged code in step 1.
- `.scratch/issue34_dump_diff.txt`: changed client-visible texts, written by each probe run.

Not touched: tests, `tests/tool_snapshot.json`, `pyproject.toml`, `.claude/CLAUDE.md`, all other
modules (they keep their headers until their own clean-up).

## Verification approach (KISS)

Existing tests call only `tableau_format_field` and `tableau_set_color_palette`, and the test
count must stay unchanged. So the behaviour check is one scratch probe, not new tests:

1. Before any edit (step 1), the probe runs ~18 tool calls in order on one probe workbook. After each call it records the
   returned text and the cached XML. It also records a full `list_tools()` dump: name,
   description, input schema, annotations and output schema. The first run writes
   `.scratch/issue34_baseline.json`.
2. Each step reruns the probe. It asserts that the calls (outputs and XML) equal the baseline,
   and that every dump difference (over the union of baseline and current keys) is one of the
   twelve allowed entries below with exactly the expected text. Differences are also written
   to `.scratch/issue34_dump_diff.txt` for the PR.
3. In step 5 the probe also asserts that all twelve entries are present (`REQUIRE_ALL_TEXTS = True`).

Always run the probe with `env_vars={"PYTHONHASHSEED": "0"}`, because `_find_ws_datasource` picks from a set.
The probe workbook has a single datasource, so the choice is deterministic anyway.

Probe run command:

```
mcp__mcp-tools-py__run_pytest_check(
    extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_issue34.py"],
    env_vars={"PYTHONHASHSEED": "0"},
)
```

Requirements from the issue for every step:

- mypy runs with `lxml-stubs` installed (dev extra).
- pylint runs explicitly.
- The formatter runs before each commit.
- `tests/test_tool_snapshot.py` runs on its own before each commit and stays unchanged.

## Client-visible text changes (old → new), for the PR

These are the only twelve allowed differences in the `list_tools()` dump.

Input-model docstrings (old: none, so pydantic emits no `description` for the model):

| Model | New docstring |
|---|---|
| `AddEncodingInput` | Input for placing a field on an encoding shelf of a worksheet. |
| `RemoveEncodingInput` | Input for clearing an encoding shelf of a worksheet. |
| `SetColorPaletteInput` | Input for setting a worksheet's mark color or color palette. |
| `SetLegendInput` | Input for showing or hiding a worksheet legend. |
| `SetAxisInput` | Input for changing a worksheet's axes. |
| `SetWorksheetFormatInput` | Input for formatting a worksheet. |
| `AddReferenceLineInput` | Input for adding a reference line to a worksheet. |
| `RemoveReferenceLineInput` | Input for removing reference lines from a worksheet. |
| `AddAnnotationInput` | Input for adding an annotation to a worksheet. |
| `RemoveAnnotationInput` | Input for removing annotations from a worksheet. |

Tool descriptions (old: the current docstring without a `Returns:` section; new: the same text plus):

| Tool | Added `Returns:` section |
|---|---|
| `tableau_add_totals` | Markdown summary of the row and column totals, or a one-line error message. |
| `tableau_apply_theme` | Markdown summary of the applied theme, or a one-line error message. |

Do not edit the docstrings of `ApplyThemeInput`, `AddTotalsInput`, `FormatFieldInput`,
`ListTooltipsInput` and `SetTooltipInput`.

## Shared conventions for all steps

`validate_filepath` docstring (same as `tools/sets.py`):

```python
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
```

Tool docstring for tools with `description=` (not client-visible; `description=` stays as it is):

```python
    """<One line, given in the step>.

    Returns:
        <One line, given in the step>.
    """
```

`ToolAnnotations` replacement keeps exactly the keys and values of the dict, for example:

```python
from mcp.types import ToolAnnotations

@mcp.tool(
    name="tableau_add_totals",
    annotations=ToolAnnotations(
        title="Add Grand Totals",
        readOnlyHint=False,
    ),
)
```

Behaviour that looks wrong but must stay as it is:

- `if field_col:` in `tableau_set_axis`.
- `tableau_apply_theme` purges old colours even when it answers "No theme properties were provided.", and it ignores an unknown dashboard name.
- `tableau_add_reference_line` ignores `custom_value`.
- `_find_ws_datasource` picks from a set.
