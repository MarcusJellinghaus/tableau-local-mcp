"""MCP tool modify_field: a field's name and properties, and a bin's size."""

import math
from typing import Annotated, Literal

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BeforeValidator, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_lookup import _find_set
from tableau_local_mcp.field_rename import _rename_field, _Renamed
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.formula_fields import _parameters_ds
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.hierarchy_xml import _refuse_in_hierarchy
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _also, _reply
from tableau_local_mcp.value_places import _value_places
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import (
    _dependency_copies,
    _dimension_type,
    _find_column_in_ds,
    _find_datasource,
)

# Tool input -> the aggregation attribute Tableau writes
_AGGREGATIONS = {
    "sum": "Sum",
    "avg": "Avg",
    "min": "Min",
    "max": "Max",
    "count": "Count",
    "countd": "CountD",
    "median": "Median",
    "attr": "Attr",
    "none": "None",
}

# Tool input -> the semantic-role attribute Tableau writes; "none" removes it
_GEO_ROLES = {
    "country": "[Country].[Name]",
    "state": "[State].[Name]",
    "city": "[City].[Name]",
    "zipcode": "[ZipCode].[Name]",
    "county": "[County].[Name]",
    "cbsa": "[CBSA/MSA].[Name]",
    "areacode": "[AreaCode].[Name]",
    "latitude": "[Geographical].[Latitude]",
    "longitude": "[Geographical].[Longitude]",
}

_NOT_SET = "(not set)"

_ONLY_FIELDS = "This tool changes fields, calculated fields, groups and bins"


def _target_column(
    tree: etree._ElementTree,
    data_source_name: str | None,
    field_name: str,
) -> etree._Element:
    """Find a field's editable <column> in the chosen datasource.

    The name matches in any letter case, and a name that is no field but a set of
    the datasource or a parameter is named as such.

    Returns:
        The column element.

    Raises:
        ToolFailure: If the field is not found; the message says why.
    """
    target_ds, _ = _find_datasource(tree, data_source_name)
    col = _editable_column(target_ds, field_name, ignore_case=True)
    if col is not None:
        return col
    if _find_set(target_ds, field_name) is not None:
        raise ToolFailure(
            f"'{field_name}' is a set. {_ONLY_FIELDS}; change a set with modify_set."
        )
    parameters = _parameters_ds(tree.getroot())
    if parameters is not None and (
        _find_column_in_ds(parameters, field_name, ignore_case=True) is not None
    ):
        raise ToolFailure(
            f"'{field_name}' is a parameter. {_ONLY_FIELDS}; change a parameter with"
            " modify_parameter."
        )
    raise ToolFailure(f"Field '{field_name}' not found. {_FIELD_NAMES_HINT}")


_MAX_SHEETS = 10  # sheets the refusal names before "and N more"


def _sheets_using(root: etree._Element, col: etree._Element) -> list[str]:
    """Return the sheets that use a field directly, each once, in file order.

    Uses through a calculation, group or set are not direct; Measure Values are.

    Returns:
        The sheet names.
    """
    ds = next(col.iterancestors("datasource"))
    uses = _find_uses(root, ds, col)
    names = [u.name for u in uses if u.direct and u.role == "use" and u.kind == "sheet"]
    return list(dict.fromkeys(names))


def _check_can_hide(root: etree._Element, col: etree._Element, name: str) -> None:
    """Refuse to hide a field that a sheet uses directly.

    Tableau empties a sheet whose field is hidden.

    Raises:
        ToolFailure: If a sheet uses the field directly; the message names at most
            ``_MAX_SHEETS`` sheets.
    """
    sheets = _sheets_using(root, col)
    if not sheets:
        return
    listed = ", ".join(f"'{s}'" for s in sheets[:_MAX_SHEETS])
    if len(sheets) > _MAX_SHEETS:
        listed += f" and {len(sheets) - _MAX_SHEETS} more"
    raise ToolFailure(
        f"'{name}' stays visible: {listed} use it directly, and"
        " Tableau empties a sheet whose field is hidden. Take it off these"
        " sheets first."
    )


def _write_description(col: etree._Element, text: str) -> None:
    """Replace a field's description with one run of ``text``."""
    desc = col.find("desc")
    if desc is None:
        desc = etree.SubElement(col, "desc")
    for child in list(desc):
        desc.remove(child)
    run = etree.SubElement(etree.SubElement(desc, "formatted-text"), "run")
    run.text = text


def _lower(value: object) -> object:
    """Lower-case a text input, so ``Sum`` is read as ``sum``.

    Returns:
        The lower-cased text; any other value unchanged.
    """
    return value.lower() if isinstance(value, str) else value


_Lower = BeforeValidator(_lower)

_PROPERTIES = (
    "new_name",
    "description",
    "hidden",
    "aggregation",
    "role",
    "geographic_role",
    "bin_size",
)


class ModifyFieldInput(ToolInput):
    """Input for changing a field's name and properties."""

    file_path: WorkbookPath
    field_name: str = Field(..., description="Field to change")
    data_source_name: str | None = Field(
        default=None, description="Datasource (auto if only one)"
    )
    new_name: str | None = Field(default=None, description="New name of the field")
    description: str | None = Field(
        default=None, description="Description; '' removes it"
    )
    hidden: bool | None = Field(default=None, description="Hide in the data pane")
    aggregation: (
        Annotated[
            Literal[
                "sum",
                "avg",
                "min",
                "max",
                "count",
                "countd",
                "median",
                "attr",
                "none",
            ],
            _Lower,
        ]
        | None
    ) = Field(default=None, description="Default aggregation")
    role: Annotated[Literal["dimension", "measure"], _Lower] | None = Field(
        default=None, description="Dimension or measure"
    )
    geographic_role: (
        Annotated[
            Literal[
                "country",
                "state",
                "city",
                "zipcode",
                "county",
                "cbsa",
                "areacode",
                "latitude",
                "longitude",
                "none",
            ],
            _Lower,
        ]
        | None
    ) = Field(default=None, description="Geographic role; 'none' removes it")
    bin_size: float | None = Field(default=None, gt=0, description="New size of a bin")


def _change(label: str, old: str, new: str) -> str:
    """Name one property change.

    Returns:
        ``"<label> <old> → <new>"``, or ``"<label> <old> (unchanged)"`` when equal.
    """
    return f"{label} {old} (unchanged)" if old == new else f"{label} {old} → {new}"


def _read_back(value: str | None, values: dict[str, str]) -> str:
    """Name a stored attribute by its tool input.

    Returns:
        The input key whose XML value matches, ignoring case; an unknown value as
        stored; ``(not set)`` when the attribute is missing.
    """
    if value is None:
        return _NOT_SET
    keys = {xml.lower(): key for key, xml in values.items()}
    return keys.get(value.lower(), value)


def _set_description(col: etree._Element, text: str) -> str:
    """Set or remove a field's description.

    Returns:
        ``description added|changed|removed|unchanged``; the text is never repeated.
    """
    desc = col.find("desc")
    old = "" if desc is None else "".join(r.text or "" for r in desc.iter("run"))
    if not text:
        if desc is None:
            return "description unchanged"
        col.remove(desc)
        return "description removed"
    if desc is not None and old == text:
        return "description unchanged"
    _write_description(col, text)
    return "description changed" if old else "description added"


def _set_hidden(col: etree._Element, hidden: bool) -> str:
    """Hide or unhide a field; the caller has checked that no sheet uses it.

    Returns:
        The change, e.g. ``hidden no → yes``.
    """
    old = "yes" if col.get("hidden") == "true" else "no"
    if hidden:
        col.set("hidden", "true")
    elif "hidden" in col.attrib:
        del col.attrib["hidden"]
    return _change("hidden", old, "yes" if hidden else "no")


def _set_role(col: etree._Element, role: str) -> str:
    """Make a field a dimension or a measure, with the type Tableau gives it.

    Returns:
        The change, e.g. ``role measure → dimension``.
    """
    old = col.get("role", "dimension")
    if role != old:
        col.set("role", role)
        datatype = col.get("datatype", "string")
        col.set(
            "type", "quantitative" if role == "measure" else _dimension_type(datatype)
        )
    return _change("role", old, role)


def _set_geographic_role(col: etree._Element, geographic_role: str) -> str:
    """Set or remove a field's geographic role.

    Returns:
        The change, e.g. ``geographic role (not set) → state``.
    """
    old = _read_back(col.get("semantic-role"), _GEO_ROLES)
    if geographic_role == "none":
        if "semantic-role" in col.attrib:
            del col.attrib["semantic-role"]
        return _change("geographic role", old, _NOT_SET)
    col.set("semantic-role", _GEO_ROLES[geographic_role])
    return _change("geographic role", old, geographic_role)


def _parameter_caption(root: etree._Element, reference: str) -> str:
    """Return the caption of the parameter a ``[Parameters].[…]`` reference names.

    Returns:
        The caption; the reference as stored when no parameter matches.
    """
    parameters = _parameters_ds(root)
    for column in parameters.findall("column") if parameters is not None else []:
        name = column.get("name", "")
        if reference == f"[Parameters].{name}":
            return column.get("caption") or _unbracket(name)
    return reference


def _old_bin_notes(
    root: etree._Element, ds: etree._Element, col: etree._Element
) -> list[str]:
    """Name what still holds values of a bin's former size.

    A worksheet filter on the plain bin stores bin numbers, which stand for other
    bins under a new size. ``%null%`` means the same under every size.

    Returns:
        A note naming the sheets with such filters, then one naming the other places;
        each only when it has something to name.
    """
    worksheets = root.find("worksheets")
    sheets: dict[str, None] = {}
    owners: dict[str, None] = {}
    shared = False
    for place in _value_places(root, ds, col):
        sheet = next(place.elem.iterancestors("worksheet"), None)
        filt = next(place.elem.iterancestors("filter"), None)
        level = place.elem.get("level", "")
        # An action or set filter names bin members too, but its column is not the
        # bin, so add_worksheet_filter can't set it
        if (
            filt is not None
            and sheet is not None
            and sheet.getparent() is worksheets
            and level.startswith("[none:")
            and filt.get("column", "").endswith(level)
        ):
            if place.value() != "%null%":
                sheets[f"'{sheet.get('name', '')}'"] = None
                shared = shared or filt.get("filter-group") is not None
            continue
        # "set 'S'" already says what it is
        named = place.owner.startswith(place.kind)
        owners[place.owner if named else f"{place.owner} ({place.kind})"] = None

    notes: list[str] = []
    if sheets:
        note = (
            "Sheet filters keep their bin numbers and now show other bins:"
            f" {', '.join(sheets)}. Set them again with add_worksheet_filter."
        )
        if shared:
            note += (
                " For a shared filter, name all its sheets in shared_worksheet_names."
            )
        notes.append(note)
    if owners:
        notes.append(f"Still list old bin values: {', '.join(owners)}.")
    return notes


def _set_bin_size(
    root: etree._Element, ds: etree._Element, col: etree._Element, size: float
) -> tuple[str, list[str]]:
    """Change the size of a bin, in its definition and every copy of it.

    Filters, colours, sorts, sets and aliases that name single bin values stay as
    they are: no value of the old bins stands for one of the new ones. A worksheet
    filter's bin numbers stand for other bins afterwards.

    Returns:
        The change, e.g. ``bin size 500 → 250``, and the notes naming the sheet
        filters that now show other bins and what still lists old bin values.

    Raises:
        ToolFailure: If the size is not finite, the field is no bin, or its size
            is a parameter.
    """
    if not math.isfinite(size):
        raise ToolFailure(f"bin_size must be a finite number, not {size}.")
    label = col.get("caption") or _unbracket(col.get("name", ""))
    calc = col.find("calculation[@class='bin']")
    if calc is None:
        raise ToolFailure(f"'{label}' is not a bin. list_fields shows the bins.")
    # A fixed size would silently break the viewers' parameter control
    if parameter := calc.get("size-parameter"):
        raise ToolFailure(
            f"The size of '{label}' is the parameter"
            f" '{_parameter_caption(root, parameter)}'; change it with"
            " modify_parameter."
        )
    old = calc.get("size") or _NOT_SET
    new = str(int(size)) if size == int(size) else str(size)
    copies = _dependency_copies(root, ds.get("name", ""), col.get("name", ""))
    for column in (col, *copies):
        definition = column.find("calculation[@class='bin']")
        if definition is not None:
            definition.set("size", new)

    notes = _old_bin_notes(root, ds, col) if old != new else []
    return _change("bin size", old, new), notes


def _rename_notes(renamed: _Renamed) -> list[str]:
    """Name what a rename also changed, kept and left untouched.

    Returns:
        The sentences of the reply after its head; empty strings for nothing.
    """
    n = renamed.copies
    copies = "" if n == 0 else f"{n} sheet cop{'y' if n == 1 else 'ies'}"
    names = ", ".join(f"'{a}'" for a in renamed.actions)
    actions = (
        f"action{'s' if len(renamed.actions) > 1 else ''} {names}" if names else ""
    )
    kept = [
        f"Kept '{renamed.old}' in the link of action '{a}': another datasource on"
        " its sheets has a field of that name."
        for a in renamed.kept
    ]
    untouched = (
        f"Not changed: '{renamed.old}' in {', '.join(renamed.untouched)}."
        if renamed.untouched
        else ""
    )
    return [_also("updated", [copies, actions]), *kept, untouched]


@mcp.tool(
    description=(
        "Change a field's name, description, hidden state, default aggregation, role"
        " (dimension or measure), geographic role or the size of a bin. Only the given"
        " properties change; give at least one. Renaming changes only the name shown,"
        " so formulas and"
        " sheets keep working; highlight, filter and URL actions get the new name too."
        " A field that a sheet uses directly can't be hidden."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_field(params: ModifyFieldInput) -> str:
    """Change the given properties of a field, the name included.

    Returns:
        One line naming each given property as old → new, then what a rename also
        updated, kept or left untouched, and after a size change which sheet filters
        show other bins and what still lists old bin values.

    Raises:
        ToolFailure: If no property is given, the field is not found, a sheet uses
            the field to hide directly, a field in a hierarchy is to become a
            measure, the bin size doesn't fit the field, or the new name is refused;
            the message says why. The workbook is then unchanged.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    if all(getattr(params, name) is None for name in _PROPERTIES):
        raise ToolFailure(
            f"Give at least one property to change: {', '.join(_PROPERTIES)}."
        )
    root = tree.getroot()
    col = _target_column(tree, params.data_source_name, params.field_name)
    ds = next(col.iterancestors("datasource"))
    label = col.get("caption", "") or _unbracket(col.get("name", ""))
    if params.hidden:
        _check_can_hide(root, col, label)
    if params.role == "measure":
        _refuse_in_hierarchy(ds, col.get("name", ""), label)

    parts: list[str] = []
    notes: list[str] = []
    if params.new_name is not None:
        renamed = _rename_field(root, ds, col, params.new_name)
        parts.append(_change("name", f"'{renamed.old}'", f"'{renamed.new}'"))
        notes = _rename_notes(renamed)
    if params.description is not None:
        parts.append(_set_description(col, params.description))
    if params.hidden is not None:
        parts.append(_set_hidden(col, params.hidden))
    if params.aggregation is not None:
        old = _read_back(col.get("aggregation"), _AGGREGATIONS)
        col.set("aggregation", _AGGREGATIONS[params.aggregation])
        parts.append(_change("aggregation", old, params.aggregation))
    if params.role is not None:
        parts.append(_set_role(col, params.role))
    if params.geographic_role is not None:
        parts.append(_set_geographic_role(col, params.geographic_role))
    if params.bin_size is not None:
        change, bin_notes = _set_bin_size(root, ds, col, params.bin_size)
        parts.append(change)
        notes += bin_notes

    _store_workbook(params.file_path, tree)
    return _reply(f"Changed field '{label}': {', '.join(parts)}.", *notes)
