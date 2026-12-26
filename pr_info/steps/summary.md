# Summary — #133: Action listing splits a field mapping when the source reference contains `&`

## Problem

A filter action keeps its field mappings in a `tsl:` link expression:

```
tsl:<dashboard %-encoded>?<target %-encoded>~s0=<<source raw>~na>&<target>~s0=<<source>~na>…
```

`_mapping_expression` (in `action_xml.py`) writes the target percent-encoded and the
source raw. `_link_mappings` (in `action_describe.py`) splits the part after the `?`
at **every** `&`. A source reference with `&` in it, such as `[ds].[none:R&D:nk]` or
`[R&D].[none:R:nk]`, therefore comes back as two broken mappings in
`tableau_list_actions` and `tableau_analyze_visuals`.

## Fix

The fix is a single line in `_link_mappings`: split with a regex instead of
`str.split("&")`.

```python
re.split(r"(?<=>)&(?=[^<>]*~s0=<)", expression.split("?", 1)[1])
```

An `&` counts as a separator only when it follows the `>` that ends one mapping and
precedes the next mapping's `target~s0=<`. The target is percent-encoded, so it can
contain no `<` or `>`. This makes `[^<>]*` match exactly one target. The lookahead
cannot cross a `>`, so a source such as `x~na>&y` stays whole. The rule fails only
for names that copy the whole syntax (`x>&y~s0=<z`), which the issue accepts.

Nothing else changes:

- The per-mapping parsing (partition at `~s0=`, strip `<` and `~na>`, `unquote` the
  target) stays as it is.
- The source is **not** percent-decoded, because it is written raw. A field named
  `Rate%20x` must read back unchanged.
- `_mapping_expression`, the written form, and the tests pinning it in
  `tests/tools/test_actions.py` stay unchanged.

## Architectural / design changes

None. The fix stays inside the existing reader function, and no module boundary,
public tool signature, data structure or written XML changes. The design decision
is to make the **reader** tolerant of both forms and leave the writer alone. Whether
Tableau itself writes `&` in a source this way cannot be checked here, so reading
must not depend on the answer.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/action_describe.py` | Modified: `import re`, change the split in `_link_mappings`, add one docstring sentence |
| `tests/tools/test_action_listing.py` | Modified: one parametrized round-trip test and one end-to-end test through both listing tools |

No files or folders are created, apart from these plan files.

## Steps

1. [step_1.md](./step_1.md): tests first, then the one-line reader fix. One commit.
