"""Find every place that names a value of a field, and follow changed group labels.

A value is named by filters and sets, colours, manual sorts, the values of a group built
on the field and the field's aliases. The values a story point saved are no such place.
"""

from copy import deepcopy
from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _USER, _is_group
from tableau_local_mcp.field_reading import (
    _chains,
    _field_names,
    _instance_columns,
    _resolve_chain,
)
from tableau_local_mcp.field_refs import _stored_parts
from tableau_local_mcp.field_uses import _sheet_datasource
from tableau_local_mcp.set_xml import _member_value
from tableau_local_mcp.xml_helpers import _dependency_copies, _ds_label

# The subtrees holding what a story point saved; they are never changed
_DELTAS = frozenset({"currentDeltas", "capturedDeltas"})


@dataclass(frozen=True)
class _Place:
    """One stored value of a field."""

    elem: etree._Element  # holds the value
    attr: str  # "member", "from", "to", "key"; "" = the text
    kind: str  # "filter", "set", "colour", "sort", "nested group", "alias"
    owner: str  # "sheet 'P'", "data source 'Sales'", "set 'S'", ...

    def value(self) -> str:
        """Return the bare value the place names.

        Returns:
            The value without its quotes.
        """
        raw = self.elem.get(self.attr, "") if self.attr else self.elem.text or ""
        return _member_value(raw)

    def write(self, value: str) -> None:
        """Store a text value in the place."""
        if self.attr:
            self.elem.set(self.attr, f'"{value}"')
        else:
            self.elem.text = f'"{value}"'


def _own_datasource(
    root: etree._Element, elem: etree._Element
) -> etree._Element | None:
    """Return the datasource the bare chains of an element belong to.

    Returns:
        The nearest top-level datasource around the element, else the datasource of the
        worksheet around it, else None.
    """
    datasources = root.find("datasources")
    for ancestor in elem.iterancestors("datasource"):
        if datasources is not None and ancestor.getparent() is datasources:
            return ancestor
    sheet = next(elem.iterancestors("worksheet"), None)
    return _sheet_datasource(root, sheet) if sheet is not None else None


def _level_datasource(
    root: etree._Element, groupfilter: etree._Element
) -> etree._Element | None:
    """Return the datasource a groupfilter's bare level belongs to.

    A filter names its datasource in its column, which can be another one than the
    worksheet's first, and a shared view's filter has no other datasource around it.

    Returns:
        The datasource of the filter's column, else that of ``_own_datasource``.
    """
    own = _own_datasource(root, groupfilter)
    filt = next(groupfilter.iterancestors("filter"), None)
    if filt is None:
        return own
    fallback = own if own is not None else root
    ds, _ = _stored_parts(root, fallback, filt.get("column", ""))
    return None if ds is root else ds


def _owner(root: etree._Element, elem: etree._Element) -> str:
    """Name what holds an element, for the reply and the refusals.

    Returns:
        E.g. ``sheet 'P'``, ``set 'S'``, ``data source 'Sales'`` or ``shared filter``.
    """
    top = root.find("datasources")
    for node in (elem, *elem.iterancestors()):
        parent = node.getparent()
        if node.tag == "worksheet":
            return f"sheet '{node.get('name', '')}'"
        if node.tag == "shared-view":
            return "shared filter"
        in_ds = parent is not None and parent.getparent() is top
        if node.tag in ("group", "column") and in_ds:
            kind = "set" if node.tag == "group" else "group"
            caption = node.get("caption") or node.get("name", "").strip("[]")
            return f"{kind} '{caption}'"
        if node.tag == "datasource" and parent is top:
            return f"data source '{_ds_label(node)}'"
    return "workbook"


def _value_places(
    root: etree._Element, ds: etree._Element, col: etree._Element
) -> list[_Place]:
    """Return every place that names a value of a field.

    A reference counts when it resolves to the field, whatever form it is stored in.

    Args:
        root: The workbook.
        ds: The field's top-level datasource.
        col: The field's column in ``ds``.

    Returns:
        The places: filters and sets, colours, sorts, group values, then aliases.
    """
    names = _field_names(root)
    instances = _instance_columns(root)
    wanted = (ds.get("name", ""), col.get("name", ""))

    def is_field(chain: str, own: etree._Element | None) -> bool:
        found = _resolve_chain(root, chain, own, names, instances)
        return found is not None and found[:2] == wanted and found[2] != "set"

    def saved(elem: etree._Element) -> bool:
        return any(a.tag in _DELTAS for a in elem.iterancestors())

    places: list[_Place] = []

    def add(elem: etree._Element, attr: str, kind: str) -> None:
        places.append(_Place(elem, attr, kind, _owner(root, elem)))

    for gf in root.iter("groupfilter"):
        attrs = [a for a in ("member", "from", "to") if gf.get(a) is not None]
        if not attrs or saved(gf):
            continue
        if is_field(gf.get("level", ""), _level_datasource(root, gf)):
            in_filter = next(gf.iterancestors("filter"), None) is not None
            for attr in attrs:
                add(gf, attr, "filter" if in_filter else "set")

    for bucket in root.iter("bucket"):
        holder = bucket.getparent()
        outer = holder.getparent() if holder is not None else None
        if holder is None or outer is None or saved(bucket):
            continue
        if holder.tag == "map" and outer.tag == "encoding":
            kind, chain = "colour", outer.get("field", "")
        elif holder.tag == "dictionary":
            kind, chain = "sort", outer.get("column", "")
        else:
            continue
        if is_field(chain, _own_datasource(root, outer)):
            add(bucket, "", kind)

    for other in ds.findall("column"):
        calc = other.find("calculation")
        if (
            calc is not None
            and _is_group(other)
            and is_field(calc.get("column", ""), ds)
        ):
            for value in calc.iterfind("bin/value"):
                add(value, "", "nested group")

    for column in (col, *_dependency_copies(root, *wanted)):
        for alias in column.iterfind("aliases/alias"):
            places.append(
                _Place(alias, "key", "alias", f"data source '{_ds_label(ds)}'")
            )
    return places


def _next_step(place: _Place) -> str:
    """Name the tool that changes what holds the value.

    Returns:
        A sentence with a leading space for a set or a filter, else "".
    """
    if place.owner.startswith("set "):
        return " Use modify_set."
    if place.owner.startswith("sheet ") or place.owner == "shared filter":
        return " Use add_worksheet_filter or remove_worksheet_filter."
    if place.owner.startswith("data source "):
        return " Use add_data_source_filter or remove_data_source_filter."
    return ""


def _empty_text(place: _Place, label: str) -> str:
    """Return the error text for a set or filter that would have no value left.

    Returns:
        The text for the ToolFailure.
    """
    if place.kind == "set":
        owner = f"{place.owner[0].upper()}{place.owner[1:]}"
        text = f"{owner} would be empty without '{label}'"
    else:
        text = f"The filter of {place.owner} shows only '{label}'"
    return f"{text}; change or remove it first.{_next_step(place)}"


def _all_but_nothing(except_filter: etree._Element) -> None:
    """Replace an ``except`` that excludes nothing any more by what it started from."""
    parent = except_filter.getparent()
    base = except_filter.find("groupfilter")
    if parent is None or base is None:
        return
    base.tail = except_filter.tail
    parent.replace(except_filter, base)
    for key, value in except_filter.attrib.items():
        if str(key).startswith(_USER):
            base.set(key, value)
    if base.get("function") == "level-members":
        base.set(f"{_USER}ui-enumeration", "all")


def _remove_member(place: _Place, label: str) -> None:
    """Take a member out of a filter or set, with the tuples and unions it empties.

    A ``crossjoin`` is one combination of values, so it goes as a whole when one of
    its parts has no value left.

    Raises:
        ToolFailure: If the filter would show nothing or the set would be empty.
    """
    node = place.elem
    while True:
        parent = node.getparent()
        if parent is None or parent.tag != "groupfilter":
            break
        function = parent.get("function")
        if function == "crossjoin":
            node = parent
        elif function == "union":
            parent.remove(node)
            if len(parent):
                return
            node = parent
        elif function == "except" and node is not parent.find("groupfilter"):
            parent.remove(node)
            if len(parent.findall("groupfilter")) == 1:
                _all_but_nothing(parent)
            return
        else:
            break
    raise ToolFailure(_empty_text(place, label))


def _drop(elem: etree._Element, child_tag: str) -> None:
    """Remove an element, then its parent when no ``child_tag`` is left in it."""
    parent = elem.getparent()
    if parent is None:
        return
    parent.remove(elem)
    holder = parent.getparent()
    if parent.find(child_tag) is None and holder is not None:
        holder.remove(parent)


def _drop_bucket(bucket: etree._Element) -> None:
    """Remove a sort's bucket, and the sort when it was the last one."""
    dictionary = bucket.getparent()
    if dictionary is None:
        return
    dictionary.remove(bucket)
    sort = dictionary.getparent()
    if dictionary.find("bucket") is None and sort is not None:
        # An emptied <default-sorts> goes too: the schema wants at least one sort
        holder = sort.getparent()
        if holder is not None and holder.tag == "default-sorts":
            _drop(sort, "*")
        elif holder is not None:
            holder.remove(sort)


def _drop_value(value: etree._Element) -> tuple[etree._Element, str] | None:
    """Remove a value from a nested group, and its label when it has no value left.

    Returns:
        (the nested group's column, the emptied label), or None while it has values.
    """
    group = value.getparent()
    calc = group.getparent() if group is not None else None
    column = calc.getparent() if calc is not None else None
    if group is None or calc is None or column is None:
        return None
    group.remove(value)
    if group.find("value") is not None:
        return None
    calc.remove(group)
    label = group.get("value", "")
    if any(other.get("value") == label for other in calc.findall("bin")):
        return None
    return column, _member_value(label)


def _sync_copies(root: etree._Element, ds: etree._Element, col: etree._Element) -> None:
    """Give every copy of a group the column's calculation and aliases."""
    calc = col.find("calculation")
    aliases = col.find("aliases")
    if calc is None:
        return
    for copy in _dependency_copies(root, ds.get("name", ""), col.get("name", "")):
        old_calc = copy.find("calculation")
        if old_calc is None:
            continue
        new_calc = deepcopy(calc)
        new_calc.tail = old_calc.tail
        copy.replace(old_calc, new_calc)
        old_aliases = copy.find("aliases")
        if old_aliases is not None:
            copy.remove(old_aliases)
        if aliases is not None:
            new_aliases = deepcopy(aliases)
            new_aliases.tail = new_calc.tail
            new_calc.addnext(new_aliases)


def _follow_labels(
    root: etree._Element,
    ds: etree._Element,
    col: etree._Element,
    labels: dict[str, str | None],
) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Rename or clean up the places that name labels of a group, and sync its copies.

    The group's own bins are already changed. A nested group that loses a label with
    its last value is followed in the same way.

    Args:
        root: The workbook.
        ds: The group's top-level datasource.
        col: The group's column in ``ds``.
        labels: Old label -> new label, or None for a removed one.

    Returns:
        The owners of the places a removed label was cleaned out of, each once, and
        (caption, emptied labels) for each nested group that lost labels.

    Raises:
        ToolFailure: If a range ends at a changed label, a filter would show nothing
            or a set would be empty.
    """
    cleaned: list[str] = []
    changed: list[etree._Element] = []
    emptied: dict[etree._Element, dict[str, str | None]] = {}
    for place in _value_places(root, ds, col):
        label = place.value()
        if label not in labels:
            continue
        new = labels[label]
        if place.attr in ("from", "to"):
            raise ToolFailure(
                f"A range in {place.owner} ends at '{label}'; "
                f"change or remove it first.{_next_step(place)}"
            )
        if place.kind == "nested group":
            nested = next(place.elem.iterancestors("column"))
            changed.append(nested)
        if new is not None:
            place.write(new)
            continue
        cleaned.append(place.owner)
        if place.kind == "nested group":
            if gone := _drop_value(place.elem):
                emptied.setdefault(gone[0], {})[gone[1]] = None
        elif place.kind == "alias":
            _drop(place.elem, "alias")
        elif place.kind == "colour":
            _drop(place.elem, "bucket")
        elif place.kind == "sort":
            _drop_bucket(place.elem)
        else:
            _remove_member(place, label)
    lost: list[tuple[str, list[str]]] = []
    for nested, gone_labels in emptied.items():
        name = nested.get("caption") or nested.get("name", "").strip("[]")
        lost.append((name, list(gone_labels)))
        owners, deeper = _follow_labels(root, ds, nested, gone_labels)
        cleaned += owners
        lost += deeper
    for group in dict.fromkeys((col, *changed)):
        _sync_copies(root, ds, group)
    return list(dict.fromkeys(cleaned)), lost


def _formulas_naming(
    root: etree._Element, ds: etree._Element, col: etree._Element, labels: list[str]
) -> list[str]:
    """Return the calculated fields that use a field and hold one of the labels as text.

    Returns:
        Their captions.
    """
    names = _field_names(root)
    instances = _instance_columns(root)
    wanted = (ds.get("name", ""), col.get("name", ""))
    captions: list[str] = []
    for source in root.findall("./datasources/datasource"):
        for column in source.findall("column"):
            calc = column.find("calculation")
            if calc is None or calc.get("class") != "tableau":
                continue
            formula = calc.get("formula", "")
            if not any(label in formula for label in labels):
                continue
            found = (
                _resolve_chain(root, chain, source, names, instances)
                for chain in _chains(formula, formula=True)
            )
            if any(f is not None and f[:2] == wanted for f in found):
                name = column.get("name", "").strip("[]")
                captions.append(column.get("caption") or name)
    return captions
