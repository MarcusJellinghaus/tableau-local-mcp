# Step 2: Zone reader in `dashboard_xml.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` (issue #99). Write the
tests first, then the code, and make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`: new `Zone`, `DashboardLayout`, `_read_dashboard`,
  `_size_text`, `_field_caption`
- `docs/architecture/architecture.md`: the `dashboard_xml.py` bullet gains "the zone reader and
  formatter" (the formatter follows in step 3)

## WHAT

```python
@dataclass(frozen=True)
class Zone:
    """One zone of a dashboard, with values as in the file."""
    depth: int        # 0 for a child of <zones>
    zone_id: str
    kind: str         # _zone_kind(zone)
    name: str         # see "Names" below; "" when there is none
    x: str
    y: str
    w: str
    h: str
    hidden: bool

@dataclass(frozen=True)
class DashboardLayout:
    """What a dashboard or story holds, for the zone lines."""
    name: str
    size: str                              # _size_text
    is_pixels: bool                        # <zones is-pixels='true'|'1'>
    is_story: bool                         # <dashboard type='storyboard'>
    zones: list[Zone]                      # own <zones> only, document order
    device_layouts: list[tuple[str, int]]  # (layout name, zone count), only layouts with zones

def _read_dashboard(root: etree._Element, db: etree._Element) -> DashboardLayout: ...
def _size_text(size: etree._Element | None) -> str: ...
def _field_caption(root: etree._Element, ref: str) -> str: ...
```

## ALGORITHM

`_read_dashboard`:
```
zones = []; walk(db.find("zones"), depth=0)   # skip when <zones> is missing
walk(parent, depth): for zone in parent.findall("zone"): zones.append(Zone(...)); walk(zone, depth + 1)
x/y/w/h/id: zone.get(attr, "?"); hidden = zone.get("hidden") in ("true", "1") or zone.get("hidden-by-user") in ("true", "1")
device_layouts: for dl in db.findall("devicelayouts/devicelayout"): n = zones under dl.find("zones"); keep (name, n) if n
```

`_size_text`:
```
if size is None or size.get("sizing-mode") == "automatic": return "automatic"
bound(lo, hi): lo == hi (set) -> lo; both -> "lo-hi"; lo -> "lo+"; hi -> "up to hi"; none -> "any"
w = bound(minwidth, maxwidth); h = bound(minheight, maxheight)
return f"{w}×{h}" if w and h are both plain numbers else f"{w} × {h}"
```

`_field_caption` (`ref` such as `[federated.x].[none:Region:nk]` or `[Parameters].[Parameter 1]`):
```
ds_part, _, col_part = ref.partition("].["); ds = top-level datasource named ds_part.lstrip("[")
parts = col_part.strip("[]").split(":"); name = ":".join(parts[1:-1]) if len(parts) >= 3 else parts[0]
col = _find_column_in_ds(ds, name) if ds is not None and name else None   # empty name: no column
return col.get("caption") or name if col is not None else ref
```

An empty name (e.g. `[federated.x].[:Measure Names]` gives `parts[0] == ""`) never reaches
`_find_column_in_ds`, which would match the first column with a role and no caption; the raw
`ref` is returned.

## Names (`Zone.name`)

| Kind | Name |
|---|---|
| `title` | text of the dashboard's `layout-options/title/formatted-text/run`, else `""` |
| `text` | text of the zone's `formatted-text/run`, else `""` |
| `filter` | `f"{_field_caption(root, param)} of {zone name}"` |
| `parameter` | `_field_caption(root, param)` |
| `image`, `web` | `url`, else `image-file-url`, else `param`, else `""` |
| any other | `zone.get("name", "")` |

Texts: runs joined, `Æ` plus a line break and any other line break become one space
(`re.sub(r"Æ?\r?\n", " ", text)`), outer spaces stripped, nothing cut.

## HOW

- `from dataclasses import dataclass`; import `_zone_kind` and `_find_column_in_ds` from
  `tableau_local_mcp.xml_helpers`.
- Nothing calls the reader yet except the tests; steps 3 to 5 use it.

## DATA

See WHAT. Values stay strings, as in the file, because the tools take the same numbers.

## TESTS

`tests/test_dashboard_xml.py` (small inline XML per case, parsed with `etree.fromstring`):

- nesting: depths and document order of three levels
- a filter zone before its sheet: kind `filter`, name `Region of Sheet 1`; with no matching
  column the name holds the raw `param`
- `_field_caption` with a ref that has no derivation (`[federated.x].[:Measure Names]`, the
  datasource holding a column with a role and no caption): returns the raw ref
- a parameter control shows the parameter's caption
- a legend `type-v2='color'` → `color-legend`; an unknown kind; the older `type` attribute
- title with text from `<layout-options><title>`; title without text → name `""`
- text with `Æ\n` and a plain `\n` → one space each
- `hidden='true'`, `hidden-by-user='1'` → hidden; `hidden='false'` → not hidden; neither → not
  hidden
- zones in `<devicelayouts>`: not in `zones`; a Phone layout with 2 zones → `[("Phone", 2)]`;
  a layout without zones isn't listed
- `is-pixels='true'` and `type='storyboard'`
- `_size_text` parametrized: no `<size>`, `automatic`, fixed `1200×900`, range
  `500-1000 × any`, one bound `500+` / `up to 1000`, equal min and max shown as fixed

Slow or integration tests: none.
