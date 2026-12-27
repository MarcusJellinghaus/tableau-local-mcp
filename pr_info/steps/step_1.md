# Step 1: Tree module `fingerprints.py` and the test fixture helper

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the tests first, then the code. One commit: tests, implementation, checks passing.

## WHERE

- New: `src/tableau_local_mcp/fingerprints.py`
- Modified: `.importlinter`: add `fingerprints` to the lowest layer: `formula_text | checks | fingerprints`
- Modified: `tests/check_samples.py`: add the fixture helper
- New: `tests/test_fingerprints.py`

## WHAT

`fingerprints.py` (imports only `re` and `lxml.etree`):

```python
def fingerprint_names(root: etree._Element) -> list[str]:
    """The stored names of the root's fingerprint attributes, then of its manifest's fingerprint entries."""

def remove_fingerprints(root: etree._Element) -> int:
    """Remove those attributes and manifest entries in place; return how many were removed."""
```

`tests/check_samples.py`:

```python
FINGERPRINT_ID = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"  # dummy

def fingerprint(prefixed: bool = True) -> tuple[tuple[str, str], tuple[str, str]]:
    """The (old, new) replacements that put all 8 attributes and the manifest entry into the sample XML."""
```

## HOW

- Module constants:
  - `_NAMES`: the 8 attribute names;
  - `_PREFIX = r"(?:_\.fcp\.WorkbookFingerprinting\.(?:true|false)\.\.\.)?"`;
  - `_ATTRIBUTE` and `_ENTRY`: compiled regexes, used with `fullmatch`;
  - `_MANIFEST = "document-format-change-manifest"`, its own copy, because this module can't import `xml_order`.
- Only the root's own attributes count, and only element children of `root.find(_MANIFEST)` (skip comments: `isinstance(child.tag, str)`).
- Removing an entry: `manifest.remove(child)`. Both callers serialize through `workbook_bytes`, which re-indents, so no tail handling is needed.
- Fixture replacements:
  - `("<workbook ", "<workbook <8 attrs> ")`, each attribute valued `FINGERPRINT_ID`;
  - `("<document-format-change-manifest>", "<document-format-change-manifest>\n    <{prefix}WorkbookFingerprinting />")`.
  - The prefix is `_.fcp.WorkbookFingerprinting.true...` when `prefixed`, else empty.

## ALGORITHM

```
attrs = [str(k) for k in root.attrib if _ATTRIBUTE.fullmatch(str(k))]
manifest = root.find(_MANIFEST)
entries = [] if manifest is None else [c for c in manifest if isinstance(c.tag, str) and _ENTRY.fullmatch(c.tag)]
names = attrs + [c.tag for c in entries]
remove: del root.attrib[a] for attrs; manifest.remove(c) for entries; return len(attrs) + len(entries)
```

## DATA

- `fingerprint_names` returns `list[str]`, empty when clean.
- `remove_fingerprints` returns `int`, 0 when clean.

## Precondition

If `sample_xml()` (`tests/check_samples.py`) holds no `<document-format-change-manifest>`, write one
line to `pr_info/.blocked.txt` and stop.

## TESTS

`tests/test_fingerprints.py`, on `etree.fromstring` of `sample_xml()` with `replace_once` applied:

- the clean sample: `fingerprint_names` is `[]`, `remove_fingerprints` returns 0;
- `fingerprint(prefixed=True)` and `fingerprint(prefixed=False)` (parametrized): 9 names, and removing returns 9;
- after removing, `fingerprint_names` is `[]` and the XML still parses after `etree.tostring`;
- the `false` prefix is matched as well;
- other `_.fcp.*` attributes and manifest entries stay;
- the same names on a non-root element stay;
- `FINGERPRINT_ID` is in no returned name.

Slow or integration tests: none.
