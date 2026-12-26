# Step 1: `twb_writer` module — indent, serialize, content check

> Prompt: Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
> with TDD: write `tests/test_twb_writer.py` first, then the module. One commit.

Nothing calls the new module yet; step 4 wires it into the save.

## WHERE

- New: `src/tableau_local_mcp/twb_writer.py`
- New: `tests/test_twb_writer.py`
- `.importlinter`: add `twb_writer` to the lowest layer: `app | state | xml_helpers | models_common | twb_writer`
- `docs/architecture/architecture.md`: add to the module list: `twb_writer.py`: write a workbook tree in Tableau's XML style and check the content is unchanged. In "Imports run one way", add `workbook_io` → `twb_writer`.

## WHAT

```python
def xml_parser() -> etree.XMLParser:
    """The parser for workbooks: remove_blank_text=False, strip_cdata=False, resolve_entities=False, no_network=True."""

def indent_copy(tree: etree._ElementTree) -> etree._ElementTree:
    """Deep copy of the tree, indented 2 spaces per level (rules below)."""

def serialize(tree: etree._ElementTree, newline: str) -> bytes:
    """Tableau's XML style, UTF-8, with `newline` ("\n" or "\r\n") as line ending."""

def source_newline(source: bytes) -> str:
    """"\r\n" if the first line of `source` ends in CR LF, else "\n"."""

def workbook_bytes(tree: etree._ElementTree, source: bytes) -> bytes:
    """indent_copy + serialize with source_newline(source) + content check.

    Raises:
        ValueError: If the written bytes parse to other content than the indented copy.
    """
```

## ALGORITHM

`indent_copy` → `_indent(elem, level)` (element children only; comments and PIs count as children
but are not recursed into):

```
children = list(elem)
if not children:
    if elem.tag != "run" and text is whitespace-only and contains "\n": elem.text = None
    return
if elem.text has non-space or any child.tail has non-space: return      # mixed content stays
elem.text = each child.tail = "\n" + "  " * (level + 1); last child.tail = "\n" + "  " * level
recurse into element children with level + 1
```

`serialize`:

```
out = "<?xml version='1.0' encoding='utf-8' ?>\n\n"
each sibling before the root (comments, PIs): written + "\n"; then root; then siblings after the root, each "\n" + written
element: "<" + qname + attrs + (" />" if no text and no children else ">" + text + children(+tails) + "</qname>")
attrs: own namespace declarations (nsmap minus parent's) as xmlns / xmlns:p, plus attributes; sorted by name, xmlns ones last
result = out + "\n"; if newline == "\r\n": replace "\n" by "\r\n" (attribute values never hold a raw "\n"); encode UTF-8
```

- Names: `{uri}local` → `prefix:local` from the element's `nsmap` (the `xml` namespace → `xml:`).
- Escaping uses two `str.maketrans` tables:
  - text: `&` `<` `>` `"` → `&amp;` `&lt;` `&gt;` `&quot;`, `\r` → `&#13;`
  - attributes: the same plus `'` → `&apos;`, `\n` → `&#10;`, `\t` → `&#9;`
- Comments → `<!--text-->`, PIs → `<?target text?>`, entities → `&name;`. CDATA is already plain text in lxml and comes out escaped.

`workbook_bytes`:

```
indented = indent_copy(tree); data = serialize(indented, source_newline(source))
try: reparsed = etree.parse(BytesIO(data), xml_parser())
except etree.XMLSyntaxError as e: raise ValueError(<content-check message>) from e
if c14n2(reparsed) != c14n2(indented): raise ValueError(<content-check message>)
return data
```

`<content-check message>`: one message for both cases ("... nothing was written, the edits are still in
memory"), so malformed output fails the save with it, not with `Error saving workbook: XMLSyntaxError`.

`c14n2` = `etree.tostring(tree, method="c14n2")`. It treats `text = ""` and `None` the same, which `_tree_hash` would not.

## DATA

- `bytes`, UTF-8, no BOM, final line break.
- `ValueError` message names the cause (content would change), says nothing was written and the edits are still in memory.

## TESTS

`tests/test_twb_writer.py` (each case built from text):

- Tableau-style text, CRLF and LF: `workbook_bytes(parse(src), src) == src`, with a declaration, a blank line, a build comment, `xmlns:user` last, `<a />`, `&quot;`, non-ASCII.
- Unordered attributes and an `xmlns` before others → sorted, `xmlns` last.
- New `SubElement` with no whitespace → indented on its own line.
- Removing an element's only child → `<worksheets />`.
- Content stays the same (c14n2 equal after a parse round trip) for: `&#13;&#10;` in a formula attribute; `'` `"` `<` `&` in attributes; CDATA; comments before the root; `<run> </run>` kept as one space; `<run>` holding only a line break kept; mixed content kept; `thumbnail` text kept as is.
- Content check, parametrized over two patches of `twb_writer.serialize`; both → `workbook_bytes` raises `ValueError` with the content-check message:
  - well-formed change: one character of an attribute value replaced (e.g. `formula='[A] * 2'` → `'[A] * 3'`);
  - not well-formed: the output cut before the root's closing tag.

Slow or integration tests: none.
