"""Read the references a workbook stores and tell which field each names.

The bracketed chains of a text, the fields, parameters and sets of every datasource, the
column instances of the workbook, and the field a chain names, with the stored internal
name and whether it names the field, the set of the same name, or either. The place
tables say which place an element of a sheet, dashboard, datasource or action stands
for.
"""

from urllib.parse import unquote

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_refs import _stored_parts
from tableau_local_mcp.formula_fields import _Field, _known_fields
from tableau_local_mcp.formula_text import (
    _CHAIN_RE,
    _escape_name,
    _is_name_chain,
    _qualifier_readings,
    _split_formula,
    _unbracket,
)
from tableau_local_mcp.xml_order import _SORT_TAGS

# Derivations of an instance that shows the field as it is: none, or a formula that
# aggregates itself
_AS_IS = frozenset({"", "None", "User"})

# Derivations whose label is not the derivation in capitals
_LABELS = {"Attribute": "ATTR"}


def _is_relation(tag: str) -> bool:
    """Tell whether a tag is a relation, plain or prefixed (``_.fcp.X.true...relation``).

    Returns:
        True for ``relation`` and any tag ending in ``.relation``.
    """
    return tag == "relation" or tag.endswith(".relation")


def _chains(text: str, *, formula: bool) -> list[str]:
    """Return the reference chains a text holds, as written.

    The text is read as it stands and percent-decoded, as URLs store names. A formula is
    split with ``_split_formula``, so names in its strings and comments are no chains; a
    broken formula, and any other text, gives every bracketed chain.

    Returns:
        The chains in text order, each once.
    """
    found: dict[str, None] = {}
    texts = dict.fromkeys((text, unquote(text)))
    for part in texts:
        chains: list[str] | None = None
        if formula:
            try:
                chains = [t for kind, t in _split_formula(part) if kind == "ref"]
            except ToolFailure:
                chains = None
        if chains is None:
            chains = _CHAIN_RE.findall(part)
        found.update(dict.fromkeys(chains))
    return list(found)


def _all_fields(ds: etree._Element) -> list[_Field]:
    """Return every field, parameter and set of a datasource.

    ``_known_fields`` keeps one entry per stored name, so a set named like a field is
    missing there; every direct ``<group>`` child not in that list is added after it.

    Returns:
        The fields of ``_known_fields``, then the groups it left out.
    """
    fields = _known_fields(ds)
    listed = {id(field.elem) for field in fields}
    for group in ds.findall("group"):
        if id(group) not in listed:
            name = group.get("name", "")
            if name:
                caption = group.get("caption", "") or _unbracket(name)
                fields.append(_Field(name, caption, group))
    return fields


def _field_names(root: etree._Element) -> dict[str, set[str]]:
    """Return the stored field names of every top-level datasource.

    Returns:
        Datasource name -> the bracketed stored names of its fields.
    """
    return {
        ds.get("name", ""): {field.name for field in _all_fields(ds)}
        for ds in root.findall("./datasources/datasource")
    }


def _instance_columns(root: etree._Element) -> dict[tuple[str, str], tuple[str, str]]:
    """Return the column and derivation of every column instance the workbook stores.

    Instances come from every ``<datasource-dependencies>`` (keyed by its ``datasource``)
    and from the ``<column-instance>`` children of a top-level datasource.

    Returns:
        (datasource name, instance name) -> (column name, derivation).
    """
    instances: dict[tuple[str, str], tuple[str, str]] = {}

    def add(ds_name: str, inst: etree._Element) -> None:
        name = inst.get("name", "")
        if ds_name and name:
            instances.setdefault(
                (ds_name, name), (inst.get("column", ""), inst.get("derivation", ""))
            )

    for deps in root.iter("datasource-dependencies"):
        for inst in deps.findall("column-instance"):
            add(deps.get("datasource", ""), inst)
    for ds in root.findall("./datasources/datasource"):
        for inst in ds.findall("column-instance"):
            add(ds.get("name", ""), inst)
    return instances


def _instance_label(
    root: etree._Element,
    ds_name: str,
    instance: str,
    instances: dict[tuple[str, str], tuple[str, str]],
) -> str:
    """Return a readable name of a column instance, e.g. ``SUM(Amount)``.

    An instance of the table column (``datatype='table'``) counts rows; an instance
    without derivation, or of a formula that aggregates itself (``User``), is the
    field's caption.

    Args:
        root: The workbook.
        ds_name: The datasource of the instance.
        instance: The bracketed instance name.
        instances: The map of ``_instance_columns(root)``.

    Returns:
        ``row count``, the caption, or ``DERIVATION(caption)``.
    """
    column, derivation = instances.get((ds_name, instance), ("", ""))
    if not column:
        return _unbracket(instance)
    tops = root.findall("./datasources/datasource")
    ds = next((d for d in tops if d.get("name") == ds_name), None)
    fields = [f for f in _all_fields(ds) if f.name == column] if ds is not None else []
    if fields and fields[0].elem.get("datatype") == "table":
        return "row count"
    caption = fields[0].caption if fields else _unbracket(column)
    if derivation in _AS_IS:
        return caption
    label = _LABELS.get(derivation, derivation.upper())
    return f"{label}({caption})"


def _resolve_chain(
    root: etree._Element,
    chain: str,
    own: etree._Element | None,
    names: dict[str, set[str]],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> tuple[str, str, str] | None:
    """Tell which field a stored reference chain names.

    A chain without a datasource part belongs to ``own``; without ``own`` it names no
    field. The rest is tried as a stored name, then as a column instance, then in its
    ``prefix:name:suffix`` readings. The owner says what the chain may name: ``set`` for
    an ``io`` instance (derivation ``InOut``), ``field`` for any other instance, ``both``
    for the bare name, which a field and a set of the same name share.

    Returns:
        (datasource name, stored name, owner); None for a chain that names no field.
    """
    ds, rest = _stored_parts(root, own if own is not None else root, chain)
    if ds is root:
        return None
    ds_name = ds.get("name", "")
    known = names.get(ds_name, set())
    if rest in known:
        return ds_name, rest, "both"
    if (ds_name, rest) in instances:
        column, derivation = instances[ds_name, rest]
        return ds_name, column, "set" if derivation == "InOut" else "field"
    for reading in _qualifier_readings(rest):
        name = (
            reading.name if _is_name_chain(reading.name) else _escape_name(reading.name)
        )
        if name in known:
            return ds_name, name, "set" if reading.prefixes[0] == "io" else "field"
    return None


# Tag -> (place, role) of the first such element a reference stands in
_PLACES: dict[str, tuple[str, str]] = {
    "rows": ("rows", "use"),
    "cols": ("columns", "use"),
    "pages": ("pages", "use"),
    "subtotals": ("subtotals", "use"),
    "filter": ("filter", "use"),
    **dict.fromkeys(_SORT_TAGS, ("sort", "use")),
    "default-sorts": ("default sort", "describes"),
    "reference-line": ("reference line", "use"),
    "reference-band": ("reference line", "use"),
    "distribution-band": ("reference line", "use"),
    "title": ("title", "use"),
    "subtitle": ("title", "use"),
    "customized-tooltip": ("tooltip text", "use"),
    "customized-label": ("label text", "use"),
    "annotation": ("annotation", "use"),
    "table-calc": ("table calculation", "use"),
    "encoding": ("colours", "describes"),
    "folder": ("folder", "organised in"),
    "drill-path": ("hierarchy", "organised in"),
    "relationship": ("relationship", "use"),
    "datasource-relationships": ("blending", "use"),
    "slices": ("filter", "use"),
    "shared-view": ("shared filter", "use"),
}

# The attr a <format> sets -> place; any other attr is "format: <attr>"
_FORMATS: dict[str, str] = {
    "text-format": "number format",
    "width": "column width",
    "height": "row height",
    "display": "header display",
}


def _format_place(elem: etree._Element) -> tuple[str, str]:
    """Return the place and role of a ``<format>``, by the attribute it sets.

    Returns:
        (``number format``, ``column width``, ... or ``format: <attr>``, ``describes``).
    """
    attr = elem.get("attr", "")
    return _FORMATS.get(attr, f"format: {attr}"), "describes"


# Child tag of <encodings> -> place; any other child is its own place
_ENCODINGS: dict[str, str] = {"text": "label", "lod": "detail", "wedge-size": "angle"}

# Dashboard zone type-v2 -> place
_ZONES: dict[str, str] = {
    "text": "text",
    "filter": "filter card",
    "paramctrl": "parameter control",
    "color": "color legend",
    "size": "size legend",
    "shape": "shape legend",
}

# Action tag, or the command of an <action>, -> place of the references in the action
_ACTION_PLACES: dict[str, str] = {
    "tsc:tsl-filter": "filter action",
    "tsc:brush": "highlight action",
    "tsc:tsl-navigate": "URL action",
    "nav-action": "go to sheet action",
    "edit-parameter-action": "parameter action",
    "edit-group-action": "set action",
}

# Owner kind of a datasource's own field -> place of a reference in its definition
_FIELD_PLACES: dict[str, str] = {
    "formula": "formula",
    "bin": "bin",
    "group": "group",
    "set": "set definition",
    "parameter": "parameter values",
}

# Calculation class of a datasource's direct column -> owner kind
_CALC_KINDS: dict[str, str] = {
    "tableau": "formula",
    "bin": "bin",
    "categorical-bin": "group",
}


def _action_place(action: etree._Element) -> str | None:
    """Return the place of the references in an action, by the action's type.

    An ``<action>`` names its type in its command; one without a command but with a
    link is a URL action, or a filter action for a ``tsl:`` link.

    Returns:
        ``filter action``, ``URL action``, ...; None for an action of unknown type.
    """
    command = action.find("command")
    if command is not None:
        return _ACTION_PLACES.get(command.get("command", ""))
    if action.tag != "action":
        return _ACTION_PLACES.get(str(action.tag))
    link = action.find("link")
    if link is None:
        return None
    is_filter = link.get("expression", "").startswith("tsl:")
    return "filter action" if is_filter else "URL action"
