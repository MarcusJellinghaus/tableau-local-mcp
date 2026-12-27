# Step 8: Command: worksheet annotations

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 8 only. Add the reader of
worksheet annotations (issue #126 D5, D13) and show them in the command's worksheet sections
only (D6). Tests first. One commit.

## WHERE

- Change `src/tableau_local_mcp/describe/sheets.py`.
- Change `src/tableau_local_mcp/describe/markdown.py` (or `describe/markdown_sheets.py` if
  step 6 created it).
- Change `tests/describe_samples.py`.

## WHAT

```python
def _annotations(ws: etree._Element) -> list[tuple[str, str]]: ...   # (class, text)
```

## HOW

- Read `table/annotations/annotation` of top-level worksheets only, never story points.
- Type: the `class` attribute (`area`, `point`, `mark`). Text: the reader in
  `describe/sheets.py` returns only `_runs_text(annotation)` — run text only, never
  `hyperlink`, one line — as the ALGORITHM shows. The Markdown writer applies
  `_readable_text` (step 6) to it; `sheets.py` never imports `markdown.py`.
- No id, and no coordinates of `point` and `mark` annotations: they are data values.
- File order (D11).

Output:

```
- annotation area: "Peak in March"
- annotation point: "Return wave"
```

## ALGORITHM

```
_annotations(ws):
    return [(a.get("class", "?"), _runs_text(a))
            for a in ws.iterfind("table/annotations/annotation")]
```

## DATA

`list[tuple[str, str]]` in file order.

## TESTS

- `tests/describe_samples.py`: the prepared workbook gets an area annotation
  (`tableau_add_annotation`) and, by XML edit, a `point` and a `mark` annotation with
  coordinates, an annotation of several runs, one with a `hyperlink` run attribute, and an
  annotation in a story point.
- `tests/describe/test_describe_sheets.py`: `_annotations` returns type and text in file order.
- `tests/describe/test_describe_markdown.py`: each annotation line appears; changing the text
  changes the line; coordinates, ids, the hyperlink and the story point annotation don't
  appear.
- Slow or integration tests: none.
