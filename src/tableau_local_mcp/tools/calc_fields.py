"""MCP tools that add, change and remove calculated fields in a datasource."""

from typing import Literal

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.describe.data_sources import _field_label
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.formula_fields import (
    _Field,
    _is_calculated_field,
    _known_fields,
    _match,
    _prepare_new_field,
    _resolve_formula,
    _self_reference_chain,
    _shown_formula,
)
from tableau_local_mcp.formula_text import (
    _calls_table_calc,
    _escape_name,
    _is_name_chain,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.workbook_io import (
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import (
    _check_formula,
    _dependency_copies,
    _find_column_in_ds,
    _find_datasource,
    _own_columns,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order


class AddCalculatedFieldInput(ToolInput):
    """Input for adding a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    field_name: str = Field(
        ...,
        description="Display name for the new calculated field (e.g., 'Profit Margin')",
        min_length=1,
        max_length=200,
    )
    formula: str = Field(
        ...,
        description="Tableau calculation formula (e.g., 'SUM([Profit]) / SUM([Sales])')",
        min_length=1,
    )
    data_type: Literal["string", "integer", "real", "boolean", "date", "datetime"] = (
        Field(default="real", description="Data type of the result")
    )
    compute_using: list[str] | None = Field(
        default=None,
        description=(
            "For a table calculation: the fields it computes along, "
            "e.g. ['Category', 'Region']"
        ),
    )


def _compute_using_refs(
    ds: etree._Element, ds_caption: str, fields: list[str]
) -> list[str]:
    """Find the fields a table calculation computes along, ignoring case.

    Returns:
        Their ``[ds].[name]`` refs, in the order given.

    Raises:
        ToolFailure: If fields aren't found; the message names all of them.
    """
    cols = [_find_column_in_ds(ds, field, ignore_case=True) for field in fields]
    missing = [f or "''" for f, c in zip(fields, cols, strict=True) if c is None]
    if missing:
        raise ToolFailure(
            f"Field(s) not found in datasource '{ds_caption}': {', '.join(missing)}."
            f" {_FIELD_NAMES_HINT}"
        )
    # The stored name is written unchanged: it may hold an escaped ] or two parts
    ds_name = ds.get("name", "")
    return [f"[{ds_name}].{c.get('name', '')}" for c in cols if c is not None]


def _write_compute_using(calc: etree._Element, refs: list[str]) -> None:
    """Replace the ``<table-calc>`` of a ``<calculation>``; no refs removes it.

    One field is written as ``ordering-field``, several as ``<order>`` children.
    """
    for old in calc.findall("table-calc"):
        calc.remove(old)
    if not refs:
        return
    table_calc = etree.SubElement(calc, "table-calc")
    table_calc.set("ordering-type", "Field")
    if len(refs) == 1:
        table_calc.set("ordering-field", refs[0])
    else:
        for ref in refs:
            etree.SubElement(table_calc, "order").set("field", ref)


_NO_TABLE_CALC = (
    "compute_using has no effect unless the formula, or a field it uses, "
    "is a table calculation."
)


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Add a Calculated Field",
    ),
)
async def add_calculated_field(params: AddCalculatedFieldInput) -> str:
    """Add a calculated field, also a table calculation, to a datasource of a workbook.

    Table calculations (running total, rank, moving average, percent of total) use
    functions such as RUNNING_SUM, RUNNING_AVG, WINDOW_SUM, WINDOW_AVG, TOTAL, RANK,
    INDEX, FIRST, LAST, LOOKUP, SIZE and PREVIOUS_VALUE; compute_using names the
    fields they compute along.

    Args:
        params (AddCalculatedFieldInput): Contains file_path, data_source_name,
            field_name, formula, data_type and compute_using.

    Returns:
        str: One line with the field's caption and internal name, plus any warnings.
    """
    _check_formula(params.formula)
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    new = _prepare_new_field(
        tree.getroot(), ds, ds_caption, params.field_name, params.formula
    )

    # Resolved before the column is inserted, so the new field is none of them
    refs = _compute_using_refs(ds, ds_caption, params.compute_using or [])
    warnings = list(new.warnings)
    if refs and not _calls_table_calc(new.formula):
        warnings.append(_NO_TABLE_CALC)

    # Create the <column> element
    number = params.data_type in ("integer", "real")
    col_elem = _insert_in_ds_order(ds, "column")
    col_elem.set("caption", new.caption)
    col_elem.set("datatype", params.data_type)
    col_elem.set("name", new.internal_name)
    col_elem.set("role", "measure" if number else "dimension")
    col_elem.set("type", "quantitative" if number else "nominal")

    # Create the nested <calculation> element
    calc_elem = etree.SubElement(col_elem, "calculation")
    calc_elem.set("class", "tableau")
    calc_elem.set("formula", new.formula)
    if refs:
        _write_compute_using(calc_elem, refs)

    _store_workbook(params.file_path, tree)
    return _reply(
        f"Added calculated field '{new.caption}' ({new.internal_name}).",
        *(f"Warning: {text}" for text in warnings),
    )


class ModifyCalculatedFieldInput(ToolInput):
    """Input for changing a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    field_name: str = Field(
        ...,
        description="Caption or internal name of the calculated field",
        min_length=1,
    )
    formula: str | None = Field(
        default=None,
        description="New Tableau calculation formula (e.g., '[Amount] / 1.07')",
        min_length=1,
    )
    data_type: (
        Literal["string", "integer", "real", "boolean", "date", "datetime"] | None
    ) = Field(
        default=None,
        description="If omitted, the type stays. Only integer <-> real can change.",
    )
    compute_using: list[str] | None = Field(
        default=None,
        description=(
            "For a table calculation: the fields it computes along. If omitted, "
            "the setting stays; [] clears it."
        ),
    )


_CHANGE_OTHERS = (
    "Change a set with modify_set, a group with modify_group, "
    "a parameter with modify_parameter, a bin with modify_field."
)


def _find_calculated_field(
    ds: etree._Element, field_name: str, ds_caption: str
) -> _Field:
    """Find the calculated field a name means, by caption or internal name.

    Only the direct calculated fields of ``ds`` are searched, so a raw field, bin, group
    or set of the same caption doesn't get in the way. The name is tried as a caption
    first, then as written when it is a bracketed internal name.

    Returns:
        The calculated field; its ``elem`` is the ``<column>``.

    Raises:
        ToolFailure: If several calculated fields match, the field isn't a calculated
            field, or no field has that name.
    """
    known = _known_fields(ds)
    calcs = [f for f in known if _is_calculated_field(ds, f.elem)]
    refs = [_escape_name(field_name)]
    if _is_name_chain(field_name):
        refs.append(field_name)
    for ref in refs:
        hits = _match(calcs, ref)
        if len(hits) == 1:
            return hits[0]
        if hits:
            names = ", ".join(h.name for h in hits)
            raise ToolFailure(
                f"'{field_name}' matches several calculated fields in datasource "
                f"'{ds_caption}': {names}. Use the internal name."
            )
    if any(_match(known, ref) for ref in refs):
        raise ToolFailure(
            f"'{field_name}' in datasource '{ds_caption}' isn't a calculated field; "
            f"only a calculated field's formula can be changed. {_CHANGE_OTHERS}"
        )
    raise ToolFailure(
        f"Unknown field '{field_name}' in datasource '{ds_caption}'."
        f" {_FIELD_NAMES_HINT} {_CHANGE_OTHERS}"
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="Change a Calculated Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def modify_calculated_field(params: ModifyCalculatedFieldInput) -> str:
    """Change the formula, datatype or compute using of an existing calculated field.

    Only what is given changes; the internal name, the caption and all other settings
    stay, so sheets, formulas and filters that use the field keep working.
    compute_using names the fields a table calculation computes along; [] clears it.
    A sheet's own setting wins over it and stays. A new formula is checked as in
    add_calculated_field: references by caption or internal name, written by
    internal name. Only a change between integer and real is possible for the
    datatype. Not detected: a change of the aggregation level (e.g. [Amount] to
    SUM([Amount])). Aliases, filter values and colours that name old results aren't
    adjusted; extract values aren't touched. Fields the new formula uses may be
    missing from a sheet's dependencies.

    Args:
        params (ModifyCalculatedFieldInput): Contains file_path, data_source_name,
            field_name, formula, data_type and compute_using.

    Returns:
        str: One line with the old formula, a changed type, the compute using set or
            cleared and any warnings.

    Raises:
        ToolFailure: If there is nothing to change, a field isn't found, the field
            isn't a calculated field, the datatype can't change, the formula can't be
            resolved, or it makes the field refer to itself; the message says why.
    """
    new_formula, new_type = params.formula, params.data_type
    using = params.compute_using
    if new_formula is None and new_type is None and using is None:
        raise ToolFailure(
            "Nothing to change: give formula, data_type or compute_using."
        )
    if new_formula is not None:
        _check_formula(new_formula)
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.data_source_name)
    field = _find_calculated_field(ds, params.field_name, ds_caption)
    col = field.elem
    calc = col.findall("calculation")[0]  # _is_calculated_field checked it is there

    current = col.get("datatype", "")
    if new_type not in (None, current) and {current, new_type} != {"integer", "real"}:
        raise ToolFailure(
            f"'{field.caption}' is {current}; only a change between integer and real "
            f"is possible. To make it {new_type}: if the field isn't used, remove it "
            "and add it again; if it is used, add a new field and swap it in."
        )

    refs = _compute_using_refs(ds, ds_caption, using or [])

    old_formula = calc.get("formula", "")
    old_shown = ""
    resolved: str | None = None
    warnings: list[str] = []
    if new_formula is not None:
        old_shown = f"Old formula: {_shown_formula(root, ds, old_formula)}."
        resolved, warnings = _resolve_formula(root, ds, new_formula)
        chain = _self_reference_chain(root, ds, col.get("name", ""), resolved)
        if chain is not None:
            raise ToolFailure(
                f"'{field.caption}' can't refer to itself: {' → '.join(chain)}."
            )
    if refs and not _calls_table_calc(resolved or old_formula):
        warnings.append(_NO_TABLE_CALC)

    # Copies differ on purpose in other settings: only what the call names follows
    copies = _dependency_copies(root, ds.get("name", ""), col.get("name", ""))
    for column in (col, *copies):
        if new_type is not None:
            column.set("datatype", new_type)
        column_calc = column.find("calculation")
        if column_calc is None:
            continue
        if resolved is not None:
            column_calc.set("formula", resolved)
        if using is not None:
            _write_compute_using(column_calc, refs)
    _store_workbook(params.file_path, tree)

    compute_using = ""
    if using is not None:
        compute_using = (
            f"Compute using set: {', '.join(using)}."
            if using
            else "Compute using cleared."
        )
    return _reply(
        f"Changed calculated field '{field.caption}'.",
        old_shown,
        f"Type: {current} → {new_type}." if new_type not in (None, current) else "",
        compute_using,
        *(f"Warning: {text}" for text in warnings),
    )


class RemoveCalculatedFieldInput(ToolInput):
    """Input for removing a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="Name of the calculated field to remove", min_length=1
    )


@mcp.tool(
    annotations=ToolAnnotations(
        title="Remove a Calculated Field",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def remove_calculated_field(params: RemoveCalculatedFieldInput) -> str:
    """Remove a calculated field from a datasource.

    Only calculated fields (those with a <calculation> element) can be removed.
    Native database columns cannot be removed. A field still in use is not
    removed; the error says where it is used.

    Args:
        params (RemoveCalculatedFieldInput): Contains file_path, data_source_name, field_name.

    Returns:
        str: One line naming the removed field.

    Raises:
        ToolFailure: If the field is not found, not a calculated field or still in
            use; the message says why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    ds, ds_caption = _find_datasource(tree, params.data_source_name)

    # Direct columns first, so an own field wins over a connection column of the
    # same name. Only a direct child with a calculation is removed.
    wanted = params.field_name.lower()
    for col in ds.findall("column") + _own_columns(ds):
        if _field_label(col).lower() != wanted:
            continue
        if col.getparent() is not ds or (
            col.find("calculation") is None and col.get("calculation") is None
        ):
            raise ToolFailure(
                f"'{params.field_name}' is not a calculated field and cannot be removed."
                " To hide it, use modify_field."
            )
        note = _remove_unused(tree.getroot(), ds, col)
        _store_workbook(params.file_path, tree)
        return _reply(f"Removed calculated field '{_field_label(col)}'.", note)

    raise ToolFailure(
        f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
        f" {_FIELD_NAMES_HINT}"
        " Remove a set with remove_set, a parameter with remove_parameter."
    )
