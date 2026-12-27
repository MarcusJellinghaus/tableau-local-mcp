# Step 1: `_manifest_has` accepts `true`-prefixed entries

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`: tests first, then the
> code. One commit: tests, code and passing checks.

## Goal

Tools and checker agree on what counts as declared. The checker reads the manifest after
`clean_fcp`: an entry `_.fcp.<Feature>.true...<Name>` counts as `<Name>`, and one with `false`
counts as absent. `_manifest_has` must do the same. Later steps rely on it.

## WHERE

- `src/tableau_local_mcp/xml_order.py`
- `tests/test_xml_order.py`

## WHAT

```python
def _entry_name(tag: str) -> str | None:
    """The feature an entry declares: the plain tag, the name after a `true` prefix, or None."""

def _manifest_has(root: etree._Element, name: str) -> bool:  # signature unchanged
```

## ALGORITHM

```
_entry_name(tag):
    if not tag.startswith("_.fcp."): return tag
    _, sep, rest = tag.partition(".true...")
    return rest if sep else None          # a `false` prefix declares nothing
_manifest_has: any(_entry_name(child.tag) in (name, "ManifestByVersion")
                   for child in manifest if isinstance(child.tag, str))
```

`_add_manifest_entry` is unchanged. Because it calls `_manifest_has`, it no longer adds a plain
entry next to a `true`-prefixed one.

## DATA

`_manifest_has` → `bool`, as before. Update its docstring: plain or `true`-prefixed names count, a
`false` prefix doesn't, and `<ManifestByVersion />` declares everything.

## TESTS

`tests/test_xml_order.py`: one parametrized test of `_manifest_has(root, "SortTagCleanup")`:
- `<SortTagCleanup />` → True
- `<_.fcp.X.true...SortTagCleanup />` → True
- `<_.fcp.X.false...SortTagCleanup />` → False
- `<ManifestByVersion />` → True
- `<_.fcp.X.true...ManifestByVersion />` → True
- `<Other />` → False
- no manifest → False
- a manifest that is not a direct child of the root → False

Plus one test: `_add_manifest_entry` leaves a manifest holding `<_.fcp.X.true...SortTagCleanup />`
unchanged.

Element names with `.` are valid XML: build the trees with `etree.fromstring`.

Slow or integration tests: none.
