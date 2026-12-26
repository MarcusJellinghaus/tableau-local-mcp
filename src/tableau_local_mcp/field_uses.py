"""Where a field, parameter or set is used in a workbook.

This module reads the references a workbook stores: the bracketed chains in a text, and
which field each chain names, with the stored internal name and whether it names the
field, the set of the same name, or either. One scan of the workbook records every
reference with the sheet, field, action or datasource it belongs to and the place it
stands in; the uses of one field are the scanned references that name it.
"""

import re
from dataclasses import dataclass, replace
from urllib.parse import unquote

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.action_xml import _ACTION_TAGS
from tableau_local_mcp.field_refs import _stored_parts
from tableau_local_mcp.formula_fields import _PARAMETERS, _Field, _known_fields
from tableau_local_mcp.formula_text import (
    _CHAIN_RE,
    _escape_name,
    _is_name_chain,
    _qualifier_readings,
    _split_formula,
    _unbracket,
)
from tableau_local_mcp.set_xml import _sets
from tableau_local_mcp.xml_helpers import _ds_label
from tableau_local_mcp.xml_order import _SORT_TAGS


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


@dataclass(frozen=True)
class _Use:
    """One place a field, parameter or set is used."""

    role: str  # "use", "describes", "organised in"
    kind: str  # sheet, dashboard, story, datasource, formula, bin, group, set, ...
    name: str  # sheet, field, action, folder or datasource name; "" for the workbook
    place: str  # "rows", "filter", "Top N", "other: <tag>", ...


@dataclass(frozen=True)
class _Ref:
    """One reference the scan found, with the use it makes."""

    key: tuple[str, str] | None  # (datasource name, stored name); None: by caption
    caption: str  # caption references only
    owner: str  # what it may name: "field", "set" or "both"
    use: _Use
    field: etree._Element | None  # the column or group of a datasource it stands in


# Tag -> (place, role) of the first such element a reference stands in
_PLACES: dict[str, tuple[str, str]] = {
    "rows": ("rows", "use"),
    "cols": ("columns", "use"),
    "pages": ("pages", "use"),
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
    "format": ("number format", "describes"),
    "folder": ("folder", "organised in"),
    "drill-path": ("hierarchy", "organised in"),
    "relationship": ("relationship", "use"),
    "datasource-relationships": ("blending", "use"),
    "slices": ("filter", "use"),
}

# Plain caption placeholder in a URL action's link, e.g. <Region>
_PLACEHOLDER_RE = re.compile(r"<([^<>\[\]]+)>")

# Child tag of <encodings> -> place; any other child is its own place
_ENCODINGS: dict[str, str] = {"text": "label", "lod": "detail", "wedge-size": "angle"}

# Dashboard zone type-v2 -> place
_ZONES: dict[str, str] = {
    "text": "text",
    "filter": "filter card",
    "paramctrl": "parameter control",
}

# Owner kind of a datasource's own field -> place of a reference in its definition
_FIELD_PLACES: dict[str, str] = {
    "formula": "formula",
    "bin": "bin",
    "group": "group",
    "set": "set definition",
}

# Calculation class of a datasource's direct column -> owner kind
_CALC_KINDS: dict[str, str] = {
    "tableau": "formula",
    "bin": "bin",
    "categorical-bin": "group",
}

# Subtrees that hold no use: table details, preview images, window state; of a
# <connection> only the parameters in its custom SQL are read
_SKIPPED = frozenset({"relation", "metadata-records", "thumbnails", "windows"})

# Owner kinds whose element's own name attribute is no reference
_NAMED_OWNERS = frozenset(
    (
        *("sheet", "dashboard", "story", "action"),
        *("parameter", "formula", "bin", "group", "set", "field"),
    )
)


@dataclass(frozen=True)
class _Ctx:
    """Where the scan stands: owner, context datasource, place and reading mode."""

    ds: etree._Element | None = None  # datasource of a bare chain
    kind: str = "workbook"
    name: str = ""
    field: etree._Element | None = None  # the datasource's own column or group
    place: str | None = None
    role: str = "use"
    mode: str = "read"  # "deps": inside <datasource-dependencies>, outside <table-calc>


def _field_of(ds: etree._Element, elem: etree._Element) -> _Field:
    """Return the field of a datasource that an element stands for.

    Returns:
        The ``_Field`` of ``_all_fields(ds)`` whose element is ``elem``.

    Raises:
        ValueError: If ``elem`` is no field, parameter or set of ``ds``.
    """
    for field in _all_fields(ds):
        if field.elem is elem:
            return field
    raise ValueError(f"<{elem.tag}> is no field of datasource '{_ds_label(ds)}'")


def _accepted_owners(ds: etree._Element, field: _Field) -> frozenset[str]:
    """Return the reference owners that name a field, parameter or set.

    Only when a set and a field share the stored name do the owners tell them apart:
    the set takes ``set`` and the bare name, the field ``field`` and the bare name.

    Returns:
        The owners a reference to ``field`` may carry.
    """
    groups = {f.elem.tag == "group" for f in _all_fields(ds) if f.name == field.name}
    if groups != {True, False}:
        return frozenset({"field", "set", "both"})
    return frozenset({"set" if field.elem.tag == "group" else "field", "both"})


class _Scanner:
    """Walk a workbook once and record every reference with the use it makes."""

    def __init__(self, root: etree._Element) -> None:
        self.root = root
        self.names = _field_names(root)
        self.instances = _instance_columns(root)
        tops = root.findall("./datasources/datasource")
        self.tops = {ds.get("name", ""): ds for ds in tops}
        self.fields = {f.elem: f for ds in tops for f in _all_fields(ds)}
        self.sets = {group for ds in tops for group in _sets(ds)}
        self.refs: list[_Ref] = []

    def walk(self, elem: etree._Element, ctx: _Ctx) -> None:
        """Record the references of an element and its subtree."""
        if not isinstance(elem.tag, str) or elem.tag in _SKIPPED:
            return
        if elem.tag == "connection":
            self._custom_sql(elem, ctx)
            return
        parent = elem.getparent()
        if elem.tag == "worksheet" and (parent is None or parent.tag != "worksheets"):
            return
        owner = self._owner(elem, ctx)
        skip_name = owner is not None and owner.kind in _NAMED_OWNERS
        ctx = self._enter(elem, owner or ctx)
        if ctx.mode == "read" and elem.tag != "column-instance":
            self._read(elem, ctx, skip_name=skip_name)
        for child in elem:
            self.walk(child, ctx)

    def _owner(self, elem: etree._Element, ctx: _Ctx) -> _Ctx | None:
        """Tell whether an element starts a new owner.

        Returns:
            The context with that owner, or None when the owner stays.
        """
        parent = elem.getparent()
        container = parent.tag if parent is not None else ""
        top = parent is not None and parent.getparent() is self.root
        name = elem.get("name", "")
        if top and container == "worksheets":
            return _Ctx(ds=self._sheet_ds(elem), kind="sheet", name=name)
        if top and container == "dashboards":
            story = elem.get("type") == "storyboard"
            return _Ctx(kind="story" if story else "dashboard", name=name)
        if top and container == "actions" and elem.tag in _ACTION_TAGS:
            return _Ctx(kind="action", name=elem.get("caption", "") or name)
        if top and container == "datasources":
            return _Ctx(ds=elem, kind="datasource", name=_ds_label(elem))
        if (
            ctx.kind == "datasource"
            and ctx.ds is not None
            and parent is ctx.ds
            and elem.tag in ("column", "group")
        ):
            field = self.fields.get(elem)
            caption = field.caption if field is not None else ""
            return replace(
                ctx,
                kind=self._field_kind(ctx.ds, elem),
                name=caption or elem.get("caption", "") or _unbracket(name),
                field=elem,
            )
        if ctx.kind in ("datasource", "folder") and elem.tag in (
            "folder",
            "drill-path",
        ):
            kind = "folder" if elem.tag == "folder" else "hierarchy"
            return replace(ctx, kind=kind, name=name)
        return None

    def _sheet_ds(self, sheet: etree._Element) -> etree._Element | None:
        """Return the datasource a sheet's bare chains belong to.

        Returns:
            The first top-level datasource but Parameters its view lists, or None.
        """
        for ref in sheet.findall("./table/view/datasources/datasource"):
            name = ref.get("name", "")
            if name != _PARAMETERS and name in self.tops:
                return self.tops[name]
        return None

    def _field_kind(self, ds: etree._Element, elem: etree._Element) -> str:
        """Return the owner kind of a datasource's direct column or group.

        Returns:
            parameter, formula, bin, group, set or field.
        """
        if elem.tag == "group":
            return "set" if elem in self.sets else "group"
        if ds.get("name") == _PARAMETERS:
            return "parameter"
        calc = elem.find("calculation")
        calc_class = calc.get("class", "") if calc is not None else ""
        return _CALC_KINDS.get(calc_class, "field")

    def _enter(self, elem: etree._Element, ctx: _Ctx) -> _Ctx:
        """Return the context inside an element: datasource, reading mode and place.

        Returns:
            The changed context; ``ctx`` when the element changes nothing.
        """
        tag = elem.tag
        if tag == "datasource-dependencies":
            ds = self.tops.get(elem.get("datasource", ""))
            return replace(ctx, ds=ds, mode="deps")
        if tag == "table-calc" and ctx.mode == "deps":
            ctx = replace(ctx, mode="read")
        column = elem.get("column", "") if tag == "filter" else ""
        if column:
            own = ctx.ds if ctx.ds is not None else self.root
            ds, _ = _stored_parts(self.root, own, column)
            if ds is not self.root:
                ctx = replace(ctx, ds=ds)
        if ctx.place is None:
            place = self._place(elem, ctx)
            if place is not None:
                ctx = replace(ctx, place=place[0], role=place[1])
        return ctx

    @staticmethod
    def _place(elem: etree._Element, ctx: _Ctx) -> tuple[str, str] | None:
        """Return the place and role an element sets, if it is in the place table.

        Returns:
            (place, role), or None for an element that sets no place.
        """
        tag = str(elem.tag)
        parent = elem.getparent()
        if parent is not None and parent.tag == "encodings":
            return _ENCODINGS.get(tag, tag), "use"
        if tag == "zone":
            zone = _ZONES.get(elem.get("type-v2", ""))
            return (zone, "use") if zone is not None else None
        if tag == "filter" and next(elem.iterancestors("extract"), None) is not None:
            return "extract filter", "use"
        if tag == "encoding" and ctx.kind == "datasource":
            return "default colours", "describes"
        return _PLACES.get(tag)

    def _read(self, elem: etree._Element, ctx: _Ctx, *, skip_name: bool) -> None:
        """Record the references in an element's attributes and text."""
        tag = str(elem.tag)
        for key, value in elem.attrib.items():
            attr = str(key)
            if attr == "caption" or (skip_name and attr == "name"):
                continue
            formula = (tag, attr) in (
                ("calculation", "formula"),
                ("groupfilter", "expression"),
            )
            place, role = self._attr_place(elem, ctx, attr)
            use = _Use(role, ctx.kind, ctx.name, place)
            target_group = tag == "param" and elem.get("name") == "target-group"
            owner = "set" if target_group and attr == "value" else None
            self._add(_chains(str(value), formula=formula), ctx, use, owner)
        if elem.text and elem.text.strip():
            place, role = self._attr_place(elem, ctx, "")
            use = _Use(role, ctx.kind, ctx.name, place)
            self._add(_chains(elem.text, formula=False), ctx, use)
        self._read_captions(elem, ctx)

    def _read_captions(self, elem: etree._Element, ctx: _Ctx) -> None:
        """Record the fields an action names by caption.

        A highlight action lists captions in ``param name='field-captions'``; a URL
        action's link holds ``<Caption>`` placeholders, as written or percent-encoded.
        """
        if next(elem.iterancestors(*_ACTION_TAGS), None) is None:
            return
        if elem.tag == "param" and elem.get("name") == "field-captions":
            captions = elem.get("value", "").split(",")
            place, role = self._attr_place(elem, ctx, "value")
        elif elem.tag == "link":
            values = [v for k, v in elem.attrib.items() if k != "caption"]
            values.append(elem.text or "")
            captions = [
                found
                for value in values
                for text in dict.fromkeys((str(value), unquote(str(value))))
                for found in _PLACEHOLDER_RE.findall(text)
            ]
            place, role = self._attr_place(elem, ctx, "")
        else:
            return
        use = _Use(role, ctx.kind, ctx.name, place)
        for caption in dict.fromkeys(c.strip() for c in captions):
            if caption:
                self.refs.append(_Ref(None, caption, "both", use, ctx.field))

    def _custom_sql(self, connection: etree._Element, ctx: _Ctx) -> None:
        """Record the parameters a connection's custom SQL names.

        Every other chain of the SQL names a database table or column, no field.
        """
        for relation in connection.iter("relation"):
            if relation.get("type") == "text" and relation.text:
                place, role = self._attr_place(relation, ctx, "")
                use = _Use(role, ctx.kind, ctx.name, place)
                chains = _chains(relation.text, formula=False)
                params = [c for c in chains if c.startswith(f"[{_PARAMETERS}].")]
                self._add(params, ctx, use)

    @staticmethod
    def _attr_place(elem: etree._Element, ctx: _Ctx, attr: str) -> tuple[str, str]:
        """Return the place and role of a reference in one attribute ("" for the text).

        Returns:
            (place, role).
        """
        place, role = ctx.place, ctx.role
        if place is None:
            if ctx.field is not None and ctx.kind in _FIELD_PLACES:
                place = _FIELD_PLACES[ctx.kind]
            else:
                place = f"other: {elem.tag}"
            role = "use"
        if (
            attr == "expression"
            and elem.tag == "groupfilter"
            and next(elem.iterancestors("filter"), None) is not None
        ):
            function = elem.get("function")
            ends = [elem, *elem.iterancestors("groupfilter")]
            if function == "order" or any(g.get("function") == "end" for g in ends):
                place = "Top N"
            elif function == "filter":
                place = "condition"
        if attr == "using":
            role = "use"
        return place, role

    def _add(
        self, chains: list[str], ctx: _Ctx, use: _Use, owner: str | None = None
    ) -> None:
        """Record every chain that names a field; ``owner`` replaces the chain's own."""
        for chain in chains:
            found = _resolve_chain(self.root, chain, ctx.ds, self.names, self.instances)
            if found is not None:
                key = (found[0], found[1])
                self.refs.append(_Ref(key, "", owner or found[2], use, ctx.field))


def _scan(root: etree._Element) -> list[_Ref]:
    """Find every reference to a field, parameter or set the workbook stores.

    Each top-level child of ``<workbook>`` is walked once; the owner, the datasource of
    bare chains and the place are passed down the walk. Connection details, preview
    images, window state, metadata records and the copies in
    ``<datasource-dependencies>`` (but their ``<table-calc>``) are not read.

    Returns:
        The references in document order.
    """
    scanner = _Scanner(root)
    for child in root:
        scanner.walk(child, _Ctx())
    return scanner.refs


def _find_uses(
    root: etree._Element, ds: etree._Element, elem: etree._Element
) -> list[_Use]:
    """Return the direct uses of one field, parameter or set.

    The field is matched by datasource, stored name and owner; only the highlight and
    URL actions, which name fields by caption, are matched by caption, in any
    datasource. A reference inside the field's own element is no use of it.

    Returns:
        The uses in document order, each once.
    """
    field = _field_of(ds, elem)
    key = (ds.get("name", ""), field.name)
    accepted = _accepted_owners(ds, field)
    hits = [
        r.use
        for r in _scan(root)
        if r.field is not elem
        and (
            (r.key == key and r.owner in accepted)
            or (r.key is None and r.caption == field.caption)
        )
    ]
    return list(dict.fromkeys(hits))
