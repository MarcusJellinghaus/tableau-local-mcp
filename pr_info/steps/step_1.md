# Step 1: the sizing planner (pure functions) in `dashboard_sizing.py`

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 1–5), then implement this step
(`pr_info/steps/step_1.md`) only. Write the tests first, then the code. Nothing touches XML
yet and no tool changes. One commit.

## WHERE

- New: `src/tableau_local_mcp/dashboard_sizing.py`
- New: `tests/test_dashboard_sizing.py`
- `.importlinter`: layer line `field_refs` becomes `field_refs | dashboard_sizing`
- `docs/architecture/architecture.md`: a bullet for `dashboard_sizing.py` in the core module list
  and `dashboard_sizing` → `xml_order` in the import rules

## WHAT

```python
_TEXT_LIKE = ("text", "title", "filter")
_CONTENT_PX = 50          # nominal height of a content child, only for its w/h share
_FALLBACK = (1200, 900)   # reference size when the dashboard gives none

@dataclass(frozen=True)
class Size:
    value: float
    unit: str             # "px" or "%"

@dataclass(frozen=True)
class Child:
    kind: str             # node type or _zone_kind word: worksheet, filter, text, title, blank, horz, vert…
    size: Size | None
    has_sheet: bool       # the child is or contains a worksheet zone
    hidden: bool = False

@dataclass(frozen=True)
class Plan:
    even: bool
    fixed: list[int | None]   # fixed-size per child; None = no is-fixed
    extents: list[float]      # pixels per child along the direction, for the w/h shares
    kept_free: int | None     # index of the child that fills the rest
    fit: bool                 # the kept free child's sheets need the fit of this direction
    notes: list[str]

@dataclass(frozen=True)
class RefSize:
    width: int
    height: int
    exact: bool               # the dashboard size is fixed
    note: str                 # "" when exact, else which size the pixels were computed for

def _parse_size(value: Any, path: str) -> Size
def _is_content(direction: str, child: Child) -> bool
def _free_runs(direction: str, children: list[Child]) -> list[range]
def _plan(direction: str, children: list[Child], length: float, exact: bool) -> Plan
def _reference_size(size: etree._Element | None) -> RefSize
def _child_boxes(box: tuple[int, int, int, int], direction: str,
                 extents: list[float], length: float) -> list[tuple[int, int, int, int]]
```

## HOW

- `_parse_size`: accepts only `'<n>px'` (whole number) and `'<n>%'` (decimals allowed), above 0,
  surrounding spaces stripped. Anything else, a plain number included, raises `ToolFailure`:
  `"{path}.size is {value!r}; use '<n>px' or '<n>%', such as '200px' or '20%'."`
- `_is_content`: `direction == "vert"`, `kind in _TEXT_LIKE` and `size is None`.
- Free child: not hidden, not content, `size is None`.
- `_free_runs`: `[]` when no child has a size and no child is content (the container will be
  even); otherwise the runs of two or more adjacent free children. Content and sized children
  break a run.
- Hidden children: `fixed=None`, extent 0, never free, never kept.
- `_plan` raises `ToolFailure` when the sizes overflow and `exact` is true; the message names
  the sum and the container's pixels.
- `_reference_size`: per dimension: fixed (the same check as `_fixed_dimension` in
  `dashboard_xml.py`: `sizing-mode` not `automatic`/`range`, `min == max`, digits) → that
  value; else the minimum, else the maximum, else `_FALLBACK`. `exact` only when both
  dimensions are fixed; a `range` or `automatic` size is never exact, even with `min == max`. `note` e.g.
  `"Pixels computed for 1200×900, the dashboard's minimum size."` (wording per source).
- `_child_boxes`: shares of the whole dashboard. Along the direction, child `i` starts at
  `start + floor(box_len * sum(extents[:i]) / length)`; its length runs to the next start, the
  last one to `start + floor(box_len * sum(extents) / length)`; every length at least 1. The
  other direction copies the container's box.

## ALGORITHM (`_plan`)

```
content = indices with _is_content; sized = indices with a size; free = the other visible ones
if not sized and not content: even, extents = length / visible count, return
px[i] = value (px) or round(value * length / 100) (%, note "20% = 240 px"); rest = length - sum(px)
if not free: if all sizes are % and abs(sum % - 100) <= 2: the largest % child is kept free,
                 its extent = the rest, length - sum(px of the other children), so the extents
                 fill the container exactly (sum(extents) == length)
             elif rest < 0: overflow (refuse if exact, else note) elif rest > 0: note empty space
             if content and rest <= 0: note "pixel sizes already fill the column"
elif rest <= 0: overflow as above
elif no free child has_sheet: fix every free child at rest / len(free); note "doesn't grow" if not exact
else: kept = last free child with has_sheet; the other free ones fixed at rest / len(free)
fit = kept is not None and some visible child is fixed or content; content extent = _CONTENT_PX,
deducted from the kept child's extent (at least 1); content and a computed px → note "approximate"
normalise: if sum(extents) > length (content without a kept child, or a noted overflow), scale
every extent by length / sum(extents) (each at least 1), so sum(extents) == length and
_child_boxes never places a child past the container's edge; fixed sizes stay as computed
```

## DATA

`Plan` as above; notes are complete sentences, ready for `_reply`.

## TESTS

`tests/test_dashboard_sizing.py`, parametrized, one row per case of the issue:

- equal shares in `horz` and `vert`, three equal children → `even`, equal extents
- `vert`: headline + chart → not even, chart kept free, `fit`; headline + chart 60% + chart 40%
  → the 60% chart kept free (decision 1, second bullet)
- `_free_runs`: `[headline, chart, chart]` → `range(1, 3)`; `[chart, filter, chart]` in `vert` → `[]`
- `[chart, filter 200px, text]` in `horz` → chart kept, text fixed at its share
- `[chart 900px, column of filters]` and `[filter 200px, text]` in `horz` → all fixed, note
- 800px + 600px + free chart on 1200 → `ToolFailure` with `exact`, note without
- percentages summing to 99 % and 101 % → largest kept free, its extent is the rest and
  `sum(extents) == length`; 150 % → overflow
- all pixels with empty rest → note; hidden child ignored
- `vert` on a 900px dashboard: headline + `450px` + `450px` → `sum(extents) == length`, every box
  of `_child_boxes` within the container, "pixel sizes already fill the column" note
- `vert`: headline + chart `'20%'` + chart → `"approximate"` note (computed px next to a content
  child)
- `[chart, filter, chart]` in `vert` → first chart fixed at its share, last chart kept free,
  `fit`
- `_parse_size`: `'200px'`, `' 20.5% '` accepted; `200`, `'0px'`, `'1.5px'`, `'20'`, `True` refused
- `_reference_size`: fixed, automatic, range with minimum, range with only maximum, half a
  minimum (fallback per dimension), `sizing-mode='range'` with equal bounds → those values,
  `exact` false
- `_child_boxes`: two halves `50000/50000`, three children sum to the container's length

Slow or integration tests: none.
