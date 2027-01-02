"""The fields a formula may use, how a reference finds its field, and resolving a formula.

A reference is matched by caption or internal name and written with the field's stored
internal name, so the formula Tableau reads never depends on a caption. New fields get a
unique internal name and a display name no other field uses.
"""

import difflib
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import (
    _BRACKET_HINT,
    _chain_names,
    _escape_name,
    _is_name_chain,
    _split_formula,
    _unbracket,
)
from tableau_local_mcp.replies import _FIELD_NAMES_HINT
from tableau_local_mcp.xml_helpers import (
    _ds_label,
    _field_candidates,
    _field_column,
    _own_columns,
    _ref_datasource,
)

_PARAMETERS = "Parameters"


@dataclass(frozen=True)
class _Field:
    """A field a formula may refer to."""

    name: str  # stored internal name, bracketed: "[Amount]", "[a].[b]"
    caption: str  # caption, or _unbracket(name) when there is none
    elem: etree._Element  # column, group, or metadata-record


def _known_fields(ds: etree._Element) -> list[_Field]:
    """Return the fields of a datasource, one per stored internal name.

    Own columns (columns with a role first, then the raw connection columns, whose name
    comes from ``_field_column``), the ``<group>`` children (sets and groups) and the
    ``<local-name>`` entries of the metadata records. Copies of other datasources' fields
    in ``<datasource-dependencies>`` are left out. The first entry of a name wins, so a
    column with a role keeps its caption over the raw column of the same name.

    Returns:
        The fields in that order.
    """
    fields: dict[str, _Field] = {}

    def add(name: str, caption: str, elem: etree._Element) -> None:
        if name and name not in fields:
            fields[name] = _Field(name, caption or _unbracket(name), elem)

    for col in _field_candidates(ds):
        name = (
            col.get("name", "")
            if col.get("role")
            else _field_column(col).get("name", "")
        )
        add(name, col.get("caption", ""), col)
    for group in ds.findall("group"):
        add(group.get("name", ""), group.get("caption", ""), group)
    for local in ds.iter("local-name"):
        record = local.getparent()
        add((local.text or "").strip(), "", record if record is not None else local)
    return list(fields.values())


def _is_calculated_field(ds: etree._Element, elem: etree._Element) -> bool:
    """Tell whether an element is a calculated field of ``ds``.

    A calculated field is a direct ``<column>`` of ``ds`` whose ``<calculation>`` has
    ``class='tableau'``; bins, groups, sets and raw columns are not.

    Returns:
        True for a calculated field of ``ds``.
    """
    if elem.tag != "column" or elem.getparent() is not ds:
        return False
    calc = elem.find("calculation")
    return calc is not None and calc.get("class") == "tableau"


def _has_physical_fields(ds: etree._Element) -> bool:
    """Tell whether a datasource lists any physical field.

    A physical field is an own column without a role (a raw connection column), a
    ``<local-name>``, or a direct column without a calculation that isn't the table
    object (``datatype='table'``).

    Returns:
        False for a datasource, e.g. a published one, that lists only calculations.
    """
    if any(not col.get("role") for col in _own_columns(ds)):
        return True
    if next(ds.iter("local-name"), None) is not None:
        return True
    return any(
        col.find("calculation") is None and col.get("datatype") != "table"
        for col in ds.findall("column")
    )


def _match(fields: list[_Field], ref: str) -> list[_Field]:
    """Find the fields a bracketed reference names.

    Levels, the first with a hit counts: exact caption, exact internal name, caption
    ignoring case, internal name ignoring case. When several fields have the exact
    caption, the one whose internal name is exactly ``ref`` wins.

    Returns:
        The fields of the first level with a hit; [] when no level has one.
    """
    text = _unbracket(ref)
    levels: tuple[Callable[[_Field], bool], ...] = (
        lambda f: f.caption == text,
        lambda f: f.name == ref,
        lambda f: f.caption.lower() == text.lower(),
        lambda f: f.name.lower() == ref.lower(),
    )
    for level, test in enumerate(levels):
        hits = [f for f in fields if test(f)]
        if not hits:
            continue
        if level == 0 and len(hits) > 1:
            exact = [f for f in hits if f.name == ref]
            if len(exact) == 1:
                return exact
        return hits
    return []


def _parameters_ds(root: etree._Element) -> etree._Element | None:
    """Return the workbook's Parameters datasource.

    Returns:
        The datasource named ``Parameters``, or None.
    """
    for ds in root.findall("./datasources/datasource"):
        if ds.get("name") == _PARAMETERS:
            return ds
    return None


def _parameter_hits(
    root: etree._Element, target: etree._Element, ref: str
) -> list[_Field]:
    """Find the parameters a reference names when it is looked up outside Parameters.

    Returns:
        The matching parameters; [] when ``target`` is the Parameters datasource.
    """
    parameters = _parameters_ds(root)
    if parameters is None or target is parameters:
        return []
    return _match(_known_fields(parameters), ref)


def _unknown_field_message(
    root: etree._Element, target: etree._Element, ref: str
) -> str:
    """Describe a reference that names no field of ``target``, with the most useful hint.

    Hints: a parameter of that name, or the row count for ``Number of Records``; else
    similar captions and the tool that lists the names. The ``]]`` hint, when the
    name holds a ``[``, comes last.

    Returns:
        The error text.
    """
    text = _unbracket(ref)
    parameter_hits = _parameter_hits(root, target, ref)
    fields = _known_fields(target)
    tables = [f for f in fields if f.elem.get("datatype") == "table"]
    if parameter_hits:
        message = (
            f"{ref} is a parameter: write "
            f"[{_PARAMETERS}].{_escape_name(parameter_hits[0].caption)}."
        )
    else:
        message = f"Unknown field {ref} in datasource '{_ds_label(target)}'."
        if text.lower() == "number of records" and tables:
            counts = ", ".join(f"COUNT({_escape_name(t.caption)})" for t in tables)
            message += f" For the number of rows write {counts}."
        else:
            similar = difflib.get_close_matches(text, [f.caption for f in fields])
            if similar:
                names = ", ".join(_escape_name(c) for c in similar)
                message += f" Similar fields: {names}."
            if target.get("name") == _PARAMETERS:
                message += " list_parameters shows the names."
            else:
                message += f" {_FIELD_NAMES_HINT}"
    if "[" in text:
        message += f" {_BRACKET_HINT}"
    return message


def _resolve_ref(root: etree._Element, ds: etree._Element, ref: str) -> str | None:
    """Return a reference written with the stored internal name of its field.

    The whole chain is tried as a field of ``ds`` first; only then its first part is
    read as a datasource, which is left out when it is ``ds`` itself.

    Returns:
        The reference to write, or None for an unknown field of a datasource that lists
        no physical fields (the reference stays as written), unless it is a bare
        parameter name.

    Raises:
        ToolFailure: For an unknown field or datasource, an ambiguous reference, or a
            field stored with unmatched brackets.
    """
    target, lookup, prefix = ds, ref, ""
    hits = _match(_known_fields(ds), ref)
    names = _chain_names(ref)
    if not hits and len(names) > 1:
        lookup = ".".join(names[1:])
        # A workbook without parameters has no Parameters datasource to search
        if _unbracket(names[0]) == _PARAMETERS and not any(
            _PARAMETERS in (d.get("name"), d.get("caption"))
            for d in root.findall("./datasources/datasource")
        ):
            raise ToolFailure(
                f"Unknown field {lookup} in datasource '{_PARAMETERS}'."
                " list_parameters shows the names."
            )
        target = _ref_datasource(root, names[0], ref)
        if target is not ds:
            prefix = _escape_name(target.get("name", "")) + "."
        hits = _match(_known_fields(target), lookup)
    if len(hits) == 1:
        hit = hits[0]
        if not _is_name_chain(hit.name):
            raise ToolFailure(
                f"Field '{hit.caption}' is stored as {hit.name}, which has unmatched "
                "brackets; it can't be used in a formula."
            )
        return prefix + hit.name
    if hits:
        found = ", ".join(h.name for h in hits)
        raise ToolFailure(
            f"{ref} matches several fields: {found}. Use the internal name."
        )
    # A bare parameter name is an error even where no physical field can be checked
    bare_parameter = lookup == ref and bool(_parameter_hits(root, target, ref))
    if (
        target.get("name") != _PARAMETERS
        and not bare_parameter
        and not _has_physical_fields(target)
    ):
        return None
    raise ToolFailure(_unknown_field_message(root, target, lookup))


def _resolve_formula(
    root: etree._Element, ds: etree._Element, formula: str
) -> tuple[str, list[str]]:
    """Return the formula with every reference written by internal name, plus warnings.

    Text outside references (code, strings, comments, line breaks) stays unchanged. A
    formula that can't be split, or a reference that can't be resolved, raises the
    ``ToolFailure`` of ``_split_formula`` or ``_resolve_ref``.

    Returns:
        The formula to write, and one warning naming the references that were kept
        unchecked because their datasource lists no physical fields ([] when none).
    """
    texts: list[str] = []
    unchecked: list[str] = []
    for kind, text in _split_formula(formula):
        resolved = _resolve_ref(root, ds, text) if kind == "ref" else text
        if resolved is None:
            unchecked.append(text)
        texts.append(text if resolved is None else resolved)
    warnings: list[str] = []
    if unchecked:
        refs = ", ".join(dict.fromkeys(unchecked))
        warnings.append(
            f"Not checked, because their datasource lists no fields: {refs}. "
            "They are written as given."
        )
    return "".join(texts), warnings


def _stored_field(
    root: etree._Element, ds: etree._Element, ref: str
) -> tuple[str, _Field] | None:
    """Find the field a stored reference names, by exact stored name.

    The whole chain is looked up in ``ds`` first; then its first part as the exact
    internal name of another datasource and the rest as a stored name in it.

    Returns:
        The prefix to show (the other datasource's escaped caption or name and a
        dot, or "") and the field; None when no field has that stored name.
    """
    for field in _known_fields(ds):
        if field.name == ref:
            return "", field
    names = _chain_names(ref)
    if len(names) < 2:
        return None
    wanted, rest = _unbracket(names[0]), ".".join(names[1:])
    for other in root.findall("./datasources/datasource"):
        if other is ds or other.get("name") != wanted:
            continue
        for field in _known_fields(other):
            if field.name == rest:
                return _escape_name(_ds_label(other)) + ".", field
    return None


def _shown_ref(root: etree._Element, ds: etree._Element, ref: str) -> str:
    """Return a stored reference by caption when the caption resolves to its field.

    Returns:
        The reference by caption, or ``ref`` unchanged.
    """
    found = _stored_field(root, ds, ref)
    if found is None:
        return ref
    prefix, field = found
    shown = prefix + _escape_name(field.caption)
    try:
        back = _resolve_ref(root, ds, shown)
    except ToolFailure:
        return ref
    return shown if back == ref else ref


def _shown_formula(root: etree._Element, ds: etree._Element, formula: str) -> str:
    """Return the formula with references by caption where each leads back to its field.

    Text outside references stays unchanged. A reference whose caption is ambiguous or
    names another field keeps its stored name, so the result resolves to the stored
    formula again.

    Returns:
        The formula to show; a stored formula that can't be split unchanged.
    """
    try:
        pieces = _split_formula(formula)
    except ToolFailure:
        return formula
    return "".join(
        _shown_ref(root, ds, text) if kind == "ref" else text for kind, text in pieces
    )


# Attributes that hold references: formulas of calculated fields and bins, the column of
# a group, the level and expression of a set's group filters
_REF_ATTRS = ("formula", "column", "level", "expression")


def _ref_keys(
    tables: dict[str, dict[str, _Field]], ds_name: str, text: str
) -> list[tuple[str, str]]:
    """Return (ds name, stored name) of every reference in text that names a known field.

    A reference is looked up by exact stored name in ``ds_name`` first, then its first
    chain part as a datasource name, which also covers the field's own datasource prefix.

    Returns:
        The keys in formula order; [] for a text ``_split_formula`` can't split.
    """
    try:
        pieces = _split_formula(text)
    except ToolFailure:
        return []
    keys: list[tuple[str, str]] = []
    for kind, ref in pieces:
        if kind != "ref":
            continue
        if ref in tables.get(ds_name, {}):
            keys.append((ds_name, ref))
            continue
        names = _chain_names(ref)
        if len(names) > 1:
            other, rest = _unbracket(names[0]), ".".join(names[1:])
            if rest in tables.get(other, {}):
                keys.append((other, rest))
    return keys


def _self_reference_chain(
    root: etree._Element, ds: etree._Element, name: str, formula: str
) -> list[str] | None:
    """Return the captions from the field back to itself when ``formula`` leads to it.

    A breadth-first walk over the fields ``formula`` uses, the fields those use, and so
    on, through calculated fields, bins, groups and sets of every datasource but
    Parameters (parameter formulas are values). Each field is visited once.

    Returns:
        The captions, e.g. ``["Net Amount", "Commission", "Net Amount"]``; None when
        ``formula`` doesn't lead back to the field ``name`` of ``ds``.
    """
    tables = {
        d.get("name", ""): {f.name: f for f in _known_fields(d)}
        for d in root.findall("./datasources/datasource")
        if d.get("name") != _PARAMETERS
    }
    target = (ds.get("name", ""), name)
    start = tables[target[0]][name].caption
    queue = deque([(target[0], [formula], [start])])
    visited: set[tuple[str, str]] = set()
    while queue:
        ds_name, texts, path = queue.popleft()
        for key in (k for text in texts for k in _ref_keys(tables, ds_name, text)):
            field = tables[key[0]][key[1]]
            if key == target:
                return [*path, field.caption]
            if key not in visited:
                visited.add(key)
                field_texts = [
                    value
                    for e in field.elem.iter("calculation", "groupfilter")
                    for a in _REF_ATTRS
                    if (value := e.get(a))
                ]
                queue.append((key[0], field_texts, [*path, field.caption]))
    return None


def _sanitize_field_name(name: str) -> str:
    """Convert a display name to a Tableau internal column name.

    Returns:
        The internal column name, like [Calculation_XXX].
    """
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    return f"[Calculation_{safe}]"


def _unique_internal_name(ds: etree._Element, display: str) -> str:
    """Return ``[Calculation_<name>]`` for a new field, numbered ``_2``, ``_3`` when taken.

    Taken are the stored names of all known fields of ``ds``, compared ignoring case.
    A removed field no longer counts, so adding it again gives it its old name back.

    Returns:
        The bracketed internal name.
    """
    base = _sanitize_field_name(display)[1:-1]
    taken = {f.name.lower() for f in _known_fields(ds)}
    candidate, n = f"[{base}]", 2
    while candidate.lower() in taken:
        candidate = f"[{base}_{n}]"
        n += 1
    return candidate


def _check_new_field_name(
    ds: etree._Element,
    name: str,
    ds_caption: str,
    *,
    own: etree._Element | None = None,
) -> str:
    """Return the name without outer spaces; ToolFailure if blank or already used.

    A name is used when a known field of ``ds`` has it as caption or as internal name
    without its brackets, ignoring case. The message names
    ``modify_calculated_field`` only when a field using the name is a calculated
    field, because only those can get a new formula.

    ``own`` is the field being renamed: a field whose element is ``own`` or whose stored
    name is ``own``'s name (its raw connection column) doesn't count, so the field may
    keep its name in another case or go back to its internal name. A rename can't change
    a formula, so the hint is then always "Use a different name."

    Returns:
        The name to store as caption.

    Raises:
        ToolFailure: If the name is blank or already used.
    """
    clean = name.strip()
    if not clean:
        raise ToolFailure("A field name can't be blank.")
    wanted = clean.lower()
    own_name = None if own is None else own.get("name")
    used = [
        f
        for f in _known_fields(ds)
        if wanted in (f.caption.lower(), _unbracket(f.name).lower())
        and f.elem is not own
        and f.name != own_name
    ]
    if used:
        hint = (
            "Use a different name or change its formula with modify_calculated_field."
            if own is None and any(_is_calculated_field(ds, f.elem) for f in used)
            else "Use a different name."
        )
        raise ToolFailure(
            f"A field named '{clean}' already exists in datasource '{ds_caption}'. "
            f"{hint}"
        )
    return clean


@dataclass(frozen=True)
class _NewField:
    """What an add tool writes for a new field."""

    caption: str
    internal_name: str
    formula: str
    warnings: list[str]


def _prepare_new_field(
    root: etree._Element, ds: etree._Element, ds_caption: str, name: str, formula: str
) -> _NewField:
    """Check the name, resolve the formula and pick the internal name of a new field.

    Runs before the column is inserted, so the field can't refer to itself and the
    ``ToolFailure`` of a blank or used name or an unresolvable formula leaves the
    workbook unchanged.

    Returns:
        The caption, internal name, resolved formula and warnings.
    """
    caption = _check_new_field_name(ds, name, ds_caption)
    resolved, warnings = _resolve_formula(root, ds, formula)
    return _NewField(caption, _unique_internal_name(ds, caption), resolved, warnings)
