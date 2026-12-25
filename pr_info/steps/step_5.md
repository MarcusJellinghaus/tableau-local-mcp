# Step 5: crafted files — archive entries and XML entities

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md` exactly:
> `_resolve_twb_path` and `_resolve_hyper_path` use the path that `ZipFile.extract` returns
> instead of joining the raw entry name. The XML parser gets `resolve_entities=False,
> no_network=True`. Write the two crafted-archive tests and the entity test first. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: `_resolve_twb_path`, `_parse_workbook` (parser)
- `src/tableau_local_mcp/hyper_engine.py`: `_resolve_hyper_path`
- `tests/test_project_dir.py`: three tests

## WHAT

No new functions. Signatures are unchanged.

## HOW

- `_resolve_twb_path`: `return z.extract(twb_name, tmpdir), filepath`.
- `_resolve_hyper_path`: `hyper_path = z.extract(hyper_names[0], tmpdir)`.
- `etree.XMLParser(remove_blank_text=False, strip_cdata=False, resolve_entities=False, no_network=True)`.

## ALGORITHM

```
with ZipFile(filepath) as z:
    name = <entry chosen as today>
    path = z.extract(name, tmpdir)   # cleans "..", drive letters and leading "/"
    return path                      # never os.path.join(tmpdir, name)
```

## DATA

The returned path always lies inside the new temp folder.

## TESTS

In `tests/test_project_dir.py`, one test per function, each parametrized over two entry names:

- `"../../decoy.twb"`; the `.hyper` test uses `"../../decoy.hyper"`;
- the absolute path of the decoy file.

Set-up:

- `monkeypatch.setattr(tempfile, "mkdtemp", ...)` returns a known folder
  `tmp_path / "a" / "b" / "extract"` (created), so the place a raw join would reach is known.
- Write a decoy with different content at that place. For `"../../decoy.twb"` that is
  `tmp_path / "a" / "decoy.twb"`; for the absolute entry, the absolute path itself.
- The archive in `tmp_path` holds the real content under the crafted name:
  `MINIMAL_TWB` for `.twb`, the bytes of `session_credit_hyper` for `.hyper`.

Tests:

- `test_resolve_twb_path_keeps_crafted_entry_inside`: `_resolve_twb_path(str(archive))`
  returns a path inside the extract folder, and its content is the archive's `MINIMAL_TWB`,
  not the decoy. It is not a refusal.
- `test_resolve_hyper_path_keeps_crafted_entry_inside`: likewise with
  `_resolve_hyper_path(str(archive))`; the returned file's bytes equal
  `session_credit_hyper`'s.

- `test_parser_does_not_expand_entities(tmp_path)`: a `.twb` in `tmp_path`: `MINIMAL_TWB`
  with `<!DOCTYPE workbook [<!ENTITY secret "EXPANDED">]>` after the XML declaration and
  `<note>&secret;</note>` inside `<workbook>`. `_parse_workbook(str(path))` →
  `"EXPANDED" not in "".join(tree.getroot().itertext())`. Element text, not an attribute or
  `tostring` (the DOCTYPE holds the word). It fails before the change: lxml resolves internal
  entities by default.

Slow or integration tests: none (no Hyper process is started; only bytes are compared).
