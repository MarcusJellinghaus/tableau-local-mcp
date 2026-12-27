"""Where a field, parameter or set is used in a workbook.

One scan of the workbook records every reference with the sheet, field, action or
datasource it belongs to and the place it stands in; the uses of one field are the
scanned references that name it. ``field_reading`` reads the references themselves. The
measures a sheet shows through Measure Values are read here too.
"""

import re
from dataclasses import dataclass, replace
from urllib.parse import unquote

from lxml import etree

from tableau_local_mcp.action_xml import _ACTION_TAGS
from tableau_local_mcp.field_lookup import _sets
from tableau_local_mcp.field_reading import (
    _AS_IS,
    _CALC_KINDS,
    _ENCODINGS,
    _FIELD_PLACES,
    _PLACES,
    _ZONES,
    _action_place,
    _all_fields,
    _chains,
    _field_names,
    _format_place,
    _instance_columns,
    _is_relation,
    _resolve_chain,
)
from tableau_local_mcp.field_refs import _stored_parts
from tableau_local_mcp.formula_fields import _PARAMETERS, _Field
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.xml_helpers import _ds_label
from tableau_local_mcp.xml_order import _SORT_TAGS


@dataclass(frozen=True)
class _Use:
    """One place a field, parameter or set is used."""

    role: str  # "use", "describes", "organised in"
    kind: str  # sheet, dashboard, story, datasource, formula, bin, group, set, ...
    name: str  # sheet, field, action, folder or datasource name; "" for the workbook
    place: str  # "rows", "filter", "Top N", "other: <tag>", ...
    direct: bool = True
    via: str = ""  # indirect only: caption of the field the place uses itself


@dataclass(frozen=True)
class _Ref:
    """One reference the scan found, with the use it makes."""

    key: tuple[str, str] | None  # (datasource name, stored name); None: by caption
    caption: str  # caption references only
    owner: str  # what it may name: "field", "set" or "both"
    use: _Use
    field: etree._Element | None  # the column or group of a datasource it stands in


# Plain caption placeholder in a URL action's link, e.g. <Region>
_PLACEHOLDER_RE = re.compile(r"<([^<>\[\]]+)>")

# The chain a shelf or encoding holds for Measure Values, and the Measure Names field
_MULTIPLE_VALUES = "[Multiple Values]"
_MEASURE_NAMES = "[:Measure Names]"

# Subtrees that hold no use: metadata records, preview images, window state. Of a
# <connection> or a relation only the parameters in custom SQL are read
_SKIPPED = frozenset({"metadata-records", "thumbnails", "windows"})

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


def _sheet_datasource(
    root: etree._Element, sheet: etree._Element
) -> etree._Element | None:
    """Return the datasource a sheet's bare chains belong to.

    Returns:
        The first top-level datasource but Parameters its view lists, or None.
    """
    tops = {ds.get("name", ""): ds for ds in root.findall("./datasources/datasource")}
    for ref in sheet.findall("./table/view/datasources/datasource"):
        name = ref.get("name", "")
        if name != _PARAMETERS and name in tops:
            return tops[name]
    return None


def _measure_name_members(sheet: etree._Element) -> list[etree._Element]:
    """Return the member groupfilters of a sheet's view filters on Measure Names.

    Returns:
        The ``groupfilter function='member'`` elements, in file order.
    """
    return [
        group
        for filt in sheet.findall("./table/view/filter")
        if filt.get("column", "").endswith(_MEASURE_NAMES)
        for group in filt.iter("groupfilter")
        if group.get("function") == "member"
    ]


def _attr_chains(elems: list[etree._Element]) -> list[str]:
    """Return the chains in the attributes and text of elements and their subtrees.

    Returns:
        The chains in file order.
    """
    texts = [
        str(text)
        for elem in elems
        for node in elem.iter()
        if isinstance(node.tag, str)
        for text in (*node.attrib.values(), node.text or "")
    ]
    return [chain for text in texts for chain in _chains(text, formula=False)]


def _measure_values(root: etree._Element, ws: etree._Element) -> list[tuple[str, str]]:
    """Return the measures a sheet shows through Measure Values.

    A sheet shows them when a chain on its rows, columns or pane encodings ends with
    ``[Multiple Values]``. Its Measure Names filter lists them as members; without
    members they are the quantitative column instances of the sheet's datasource
    dependencies that no shelf, encoding, view filter or sort uses, and one used
    instance, sum or ``usr:`` first, of each ``role='measure'`` dependency without one.

    Returns:
        (datasource name, bracketed instance name) per measure, in file order; [] for a
        sheet without Measure Values.
    """
    own = _sheet_datasource(root, ws)

    def split(chain: str) -> tuple[str, str] | None:
        ds, rest = _stored_parts(root, own if own is not None else root, chain)
        return None if ds is root else (ds.get("name", ""), rest)

    shelves = [
        *ws.findall("./table/rows"),
        *ws.findall("./table/cols"),
        *ws.findall("./table/panes/pane/encodings/*"),
    ]
    shelf_chains = _attr_chains(shelves)
    if not any(chain.endswith(_MULTIPLE_VALUES) for chain in shelf_chains):
        return []
    members = [
        found
        for group in _measure_name_members(ws)
        if (found := split(group.get("member", "").strip('"'))) is not None
    ]
    if members:
        return list(dict.fromkeys(members))
    view = ws.find("./table/view")
    if view is None:
        return []
    used_elems = [e for e in view if e.tag == "filter" or e.tag in _SORT_TAGS]
    used = {split(chain) for chain in shelf_chains + _attr_chains(used_elems)}
    quantitative = [
        (deps.get("datasource", ""), inst)
        for deps in view.findall("datasource-dependencies")
        for inst in deps.findall("column-instance[@type='quantitative']")
    ]
    measures = {
        (deps.get("datasource", ""), col.get("name", ""))
        for deps in view.findall("datasource-dependencies")
        for col in deps.findall("column[@role='measure']")
    }
    names = [(ds, inst.get("name", "")) for ds, inst in quantitative]
    cols = [(ds, inst.get("column", "")) for ds, inst in quantitative]
    shown = {name for name in names if name not in used}
    covered = {col for col, name in zip(cols, names, strict=True) if name in shown}
    # Tableau shows each measure of the sheet, also one whose instances are all used
    rank = [inst.get("derivation") not in ("Sum", "User") for _, inst in quantitative]
    for _, name, col in sorted(zip(rank, names, cols, strict=True), key=lambda q: q[0]):
        if col in measures and col not in covered:
            shown.add(name)
            covered.add(col)
    return [c for c in dict.fromkeys(names) if c in shown]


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
        # Measure Names members already recorded as Measure Values
        self.members: set[etree._Element] = set()

    def walk(self, elem: etree._Element, ctx: _Ctx) -> None:
        """Record the references of an element and its subtree."""
        if not isinstance(elem.tag, str) or elem.tag in _SKIPPED:
            return
        if elem in self.members:
            return
        if elem.tag == "connection" or _is_relation(elem.tag):
            self._custom_sql(elem, ctx)
            return
        parent = elem.getparent()
        if elem.tag == "worksheet" and (parent is None or parent.tag != "worksheets"):
            return
        owner = self._owner(elem, ctx)
        if owner is not None and owner.kind == "sheet":
            self._measure_values(elem, owner)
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
        grand = parent.getparent() if parent is not None else None
        top = grand is self.root
        name = elem.get("name", "")
        if top and container == "worksheets":
            return _Ctx(ds=_sheet_datasource(self.root, elem), kind="sheet", name=name)
        if top and container == "dashboards":
            story = elem.get("type") == "storyboard"
            return _Ctx(kind="story" if story else "dashboard", name=name)
        # A workbook or datasource action; its bare chains name the datasource's fields
        action = container == "actions" and elem.tag in _ACTION_TAGS
        if action and (top or grand is ctx.ds):
            caption = elem.get("caption", "") or name
            return _Ctx(ds=ctx.ds, kind="action", name=caption)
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

    def _measure_values(self, sheet: etree._Element, ctx: _Ctx) -> None:
        """Record the measures a sheet shows through Measure Values.

        Each is one use, ``Measure Values (<derivation>)``; the Measure Names members
        that list them are not read again, so a member is no ``filter`` use as well.
        """
        measures = _measure_values(self.root, sheet)
        if not measures:
            return
        self.members.update(_measure_name_members(sheet))
        for ds_name, instance in measures:
            ds = self.tops.get(ds_name)
            found = _resolve_chain(self.root, instance, ds, self.names, self.instances)
            if found is None:
                continue
            derivation = self.instances.get((ds_name, instance), ("", ""))[1]
            how = derivation.lower() if derivation not in _AS_IS else "as is"
            use = _Use("use", "sheet", ctx.name, f"Measure Values ({how})")
            self.refs.append(_Ref((found[0], found[1]), "", found[2], use, None))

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
        if tag in ("currentDeltas", "capturedDeltas"):
            return "story point value", "use"
        parent = elem.getparent()
        if parent is not None and parent.tag == "encodings":
            return _ENCODINGS.get(tag, tag), "use"
        if tag == "zone":
            zone = _ZONES.get(elem.get("type-v2", ""))
            if zone is None:
                return None
            layout = next(elem.iterancestors("devicelayout"), None)
            if layout is not None:
                device = layout.get("name", "device").lower()
                zone = f"{zone} in the {device} layout"
            return zone, "use"
        if ctx.kind == "action" and tag in _ACTION_TAGS:
            action = _action_place(elem)
            return (action, "use") if action is not None else None
        if tag == "filter" and next(elem.iterancestors("extract"), None) is not None:
            return "extract filter", "use"
        if tag == "encoding" and ctx.kind == "datasource":
            return "default colours", "describes"
        if tag == "format":
            return _format_place(elem)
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

    def _custom_sql(self, subtree: etree._Element, ctx: _Ctx) -> None:
        """Record the parameters the custom SQL of a connection or relation names.

        Custom SQL is the text of a ``type='text'`` relation, plain or prefixed, in a
        ``<connection>`` or in the object graph. Every other chain of the SQL names a
        database table or column, no field.
        """
        use = _Use("use", ctx.kind, ctx.name, "custom SQL")
        for relation in subtree.iter():
            if not isinstance(relation.tag, str) or not _is_relation(relation.tag):
                continue
            if relation.get("type") == "text" and relation.text:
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
            place != "story point value"
            and attr == "expression"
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


def _indirect(
    refs: list[_Ref], start: list[_Ref], target: etree._Element
) -> list[_Use]:
    """Return the uses a field reaches through the formulas, bins, groups and sets.

    The walk follows the scanned references from each field that uses the target to the
    fields that use it in turn, each field once, so a cycle ends. A place outside the
    datasource fields that uses a reached field is an indirect use of the target. A
    parameter is not followed: it takes only its list of values from the field it is
    bound to (``source-field``), so the places that show it don't use that field.

    Returns:
        The indirect uses in walk order, ``via`` the caption of the reached field.
    """

    def passes_on(ref: _Ref) -> bool:
        return ref.use.role == "use" and ref.use.kind != "parameter"

    queue = [r.field for r in start if r.field is not None and passes_on(r)]
    seen = {target, *queue}
    found: list[_Use] = []
    while queue:
        elem = queue.pop(0)
        ds = elem.getparent()
        if ds is None:
            continue
        field = _field_of(ds, elem)
        key = (ds.get("name", ""), field.name)
        accepted = _accepted_owners(ds, field)
        for ref in refs:
            if ref.key != key or ref.owner not in accepted or ref.use.role != "use":
                continue
            if ref.field is None:
                found.append(replace(ref.use, direct=False, via=field.caption))
            elif passes_on(ref) and ref.field not in seen:
                seen.add(ref.field)
                queue.append(ref.field)
    return found


def _find_uses(
    root: etree._Element, ds: etree._Element, elem: etree._Element
) -> list[_Use]:
    """Return the direct and indirect uses of one field, parameter or set.

    The field is matched by datasource, stored name and owner; only the highlight and
    URL actions, which name fields by caption, are matched by caption, in any
    datasource. A reference inside the field's own element is no use of it. The
    indirect uses follow the same scan through the fields that use this one.

    Returns:
        The direct uses in document order, then the indirect ones, each once.
    """
    field = _field_of(ds, elem)
    key = (ds.get("name", ""), field.name)
    accepted = _accepted_owners(ds, field)
    refs = _scan(root)
    hits = [
        r
        for r in refs
        if r.field is not elem
        and (
            (r.key == key and r.owner in accepted)
            or (r.key is None and r.caption == field.caption)
        )
    ]
    direct = [r.use for r in hits]
    return list(dict.fromkeys(direct + _indirect(refs, hits, elem)))
