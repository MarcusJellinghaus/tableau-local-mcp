# Step 3: read_xml, search

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`. Step 2 is done. Implement
> step 3 only, tests first. Follow `.claude/CLAUDE.md`.

## WHERE

- `src/tableau_local_mcp/tools/read_xml.py`
- `tests/tools/test_read_xml.py`, snapshots, docs listed below

## WHAT

```python
search: str | None = Field(default=None, min_length=1, description=...)

def _part_labels(root, spans) -> dict[int, str]      # line number -> part it is in
def _hit(line: str, needle: str) -> str | None       # the shown line, None without a match
```

## HOW

- `search` alone searches the whole workbook; with one part input it searches only that part.
  Two parts are still refused. Neither a part nor `search` is refused, naming all five inputs.
- Search runs on the same hidden, numbered lines as showing. Reuse `_cut`.
- Labels: the top-level tag (through `_local`), overridden by `worksheet <name>`,
  `dashboard <name>` and `data source <caption or name>`; other lines `workbook`.
- Lines of `thumbnails` are skipped; the docstring says so.
- Docstring adds: plain text, ignoring case, one hit per line, no regular expressions.
  The text is not stripped.

## ALGORITHM

`_hit`:

```
shown = line; if needle.casefold() not in shown.casefold(): shown = html.unescape(line)
if still not in it: return None
replace line breaks and tabs (from &#10; etc.) by spaces, strip
longer than 200 characters: keep 200 around the hit, mark cut ends with "…"
return shown
```

Tool:

```
hits = [(n, f"{labels[n]}, line {n}: {shown}") for searched lines n]
total = len(hits); rest = hits with n >= (first_line or 1)
head = f"{total} matches"; cut rest with _cut
if cut: closing "K of M matches shown; continue with first_line=<n of the next hit>"
```

## DATA

- Head with the total, e.g. `3 matches for 'filter-group':` (after `Includes unsaved edits.`).
- One hit per line: `worksheet Sales, line 212: <line>`.
- No match is a normal reply, `No matches for '…'.`, not an error. A `first_line` past the last
  hit says that there are matches but none from that line on.

## TESTS

`tests/tools/test_read_xml.py`:

- No, one and many matches; case ignored.
- `"West"` with quotes finds `&quot;West&quot;`.
- Search within a part finds nothing outside it.
- A long result names `first_line`, and that call gives the rest.
- A long line is shortened around the hit.
- `thumbnails` are not searched.
- A search for each hidden secret of step 2 gives no hit.
- A hit's line number, sent as `first_line` with its part, shows that line first.

Also update both snapshots as in step 2.

Slow or integration tests: none.

## Docs

- `README.md`: the `read_xml` line names `search`.
- `docs/workbook-structure.md`: `read_xml(search?, …)`.
- `docs/architecture/architecture.md`: the `tools/read_xml.py` text names search, run on the
  hidden text.
