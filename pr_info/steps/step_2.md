# Step 2: `url` and `background_color`

## LLM prompt

> Read issue #263, `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`. Implement step 2
> only, tests first.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_item_modify.py`
- `src/tableau_local_mcp/tools/dashboard_items.py` (`_check_values`)
- `src/tableau_local_mcp/dashboard_layout_xml.py` (`_zone_name`)

## WHAT

```python
url: str | None          # "image, web: the new URL"
background_color: str | None
    # "text, title, blank, image, web: #RRGGBB; 'none' removes it"

_CONTENT_INPUTS: dict[str, frozenset[str]]   # zone kind -> inputs it takes

def _check_content(zone: etree._Element, changes: dict[str, str]) -> None
def _set_background(zone: etree._Element, value: str) -> None
def _set_url(zone: etree._Element, kind: str, url: str) -> None
def _device_note(db: etree._Element, zone: etree._Element) -> str
```

Table in this step: `text`, `title`, `blank` take `background_color`; `image`, `web` also
`url`.

## HOW

- `changes` holds the content inputs that are not None.
- Nothing given: `No changes specified. Give x, y, w, h, url or background_color.`
- Kind from `_zone_kind`. Refusal:
  `Item 5 has the type 'worksheet' and takes no url.`
- `url.strip() == ""`: refused, naming `remove_dashboard_item`. `background_color` other than
  `'none'` goes through `_check_color` (refuses empty).
- The existing move/resize block runs only if x, y, w or h is given, including the
  `_edge_notes` call.
- Image: set `param` and `image-file-url`. Web: set `url`. No other attribute changes.
- `_zone_name`: image → `image-file-url`, else `param`, else `url`. Web stays as it is.
- `_check_values` in `dashboard_items.py`: an image or web `url` of only spaces is refused
  with the existing message.
- Tool description and docstrings: say what can be changed and that inputs left out stay;
  drop "It changes no text, link or colour".

## ALGORITHM

```
_set_background: fmt = zone.find("zone-style/format[@attr='background-color']")
  if value == "none": remove fmt if there; return
  if no fmt: use or append <zone-style> (last child of the zone), add <format> in it
  fmt.set("value", value)

_device_note: names = devicelayouts whose zones have the same id and _zone_kind
call it when changes and (kind != "title" or "background_color" in changes)
```

## DATA

Reply `Changed item 5 on 'Dash'.` plus the existing notes, plus
`Not changed: the copy of item 5 in the Phone device layout.` (names joined with "and").

## TESTS

- `tests/tools/test_dashboard_item_modify.py` (created in step 1):
  - `url` on image and web; `background_color` on text, title, blank, image, web
    (parametrized), including replacing and `'none'` (also when there is none)
  - place, size, other attributes and other `zone-style` formats (border, margin) unchanged;
    an image's `url` (click link) survives
  - refused: each input on a kind that doesn't take it, among them worksheet, container and
    `dashboard-object`; empty and space-only `url`; empty colour; XML unchanged
  - a `dashboard-object` zone can still be moved
  - move and change in one call; in a container, a content-only call needs no `w`/`h`
  - device note with and without a matching device zone
- `tests/tools/test_dashboard_failures.py`: new "No changes" message.
- `tests/tools/test_dashboard_items.py`: add refuses a space-only `url`.
- `tests/test_dashboard_layout_xml.py`: image with a link is named by its image address.
- New `tests/schema_cases/cases_item_content.py` (add to `all_cases.py`;
  `cases_dashboards.py` is near the size limit): url of an added image, set background,
  remove background. They also prove idempotency.
- Snapshots: regenerate with the env var `UPDATE_TOOL_SNAPSHOT=1` on the pytest run, review
  the diff, rerun without it. Do the same for `tests/reply_snapshot.json` with
  `UPDATE_REPLY_SNAPSHOT=1`: the new schema cases join `CASES`, which
  `test_reply_snapshot.py` checks too.
- `tests/test_mcp_client.py`: raise `TOOL_LIST_LIMIT` if the size test fails.
- Slow or integration tests: none.
