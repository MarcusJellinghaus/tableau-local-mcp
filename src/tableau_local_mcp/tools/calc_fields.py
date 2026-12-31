"""MCP tools that list, add, change and remove calculated fields in a datasource."""

from typing import Literal

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.describe.datasources import CalcInfo, _field_label, _read_calcs
from tableau_local_mcp.describe.field_parts import _detail_lines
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
    _unbracket,
)
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit, _fit_groups, _matches, _quoted
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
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


@mcp.tool(
    name="tableau_list_calculated_fields",
    annotations=ToolAnnotations(
        title="List Calculated Fields with Formulas",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_calculated_fields(params: DatasourceSelector) -> str:
    """List the calculated fields of a datasource: an overview, or the details of the fields named.

    Bins and groups count as calculated fields, as in tableau_describe_workbook.
    Without `name`: the names in three groups, calculated fields, bins (`<name> (bin of
    <field>)`) and groups (`<name> (group of <field>)`). With `name`: each field whose
    caption or internal name contains it, with its internal name and data type; a
    calculated field adds its full formula, a bin its size or size parameter, and, when
    set, hidden, folder, description, aliases, group members and compute using. Formulas
    show fields by caption where the caption leads back to the field, so they work as
    input again. Fields with equal captions show their internal names.

    Args:
        params (DatasourceSelector): filepath, optional datasource_name and name.

    Returns:
        str: Plain lines; a long reply ends after a complete name with "N of M shown,
        filter by name".
    """
    tree = _parse_workbook(params.filepath)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    calcs = _read_calcs(root, ds)
    if not calcs:
        return f"No calculated fields found in datasource '{ds_caption}'."

    if params.name:
        needle = params.name
        hits = [c for c in calcs if _matches(needle, c.label, c.internal)]
        if not hits:
            return f"No calculated field in '{ds_caption}' matches '{needle}'."
        return _fit(
            [
                "\n".join(
                    [_calc_details(c), *_detail_lines(root, ds, _unbracket(c.internal))]
                )
                for c in hits
            ],
            head=(
                f"{ds_caption}: {len(hits)} of {len(calcs)} calculated fields "
                f"match '{needle}'"
            ),
            hint="name",
        )

    groups: dict[str, list[str]] = {"calculated fields": [], "bins": [], "groups": []}
    for c in calcs:
        if c.kind == "calculated":
            groups["calculated fields"].append(c.label)
        else:
            groups[f"{c.kind}s"].append(f"{c.label} ({c.kind} of {c.source})")
    return _fit_groups(
        [(group, names) for group, names in groups.items() if names],
        head=f"{ds_caption}: {len(calcs)} calculated fields",
        hint="name",
    )


def _calc_details(calc: CalcInfo) -> str:
    """Return the details of one calculated field, bin or group.

    Returns:
        ``label: internal [name], datatype``, then ``, bin of F, size S`` for a bin,
        ``, group of F`` for a group, or a ``formula: …`` line with the full formula.
    """
    parts = [f"internal {calc.internal}", calc.datatype]
    if calc.kind != "calculated":
        parts.append(f"{calc.kind} of {calc.source}")
    if calc.bin_size:
        parts.append(calc.bin_size)
    text = f"{_quoted(calc.label)}: {', '.join(parts)}"
    if calc.kind == "calculated":
        text += f"\nformula: {calc.formula}"
    return text


class AddCalculatedFieldInput(BaseModel):
    """Input for adding a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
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
        description="Tableau calculation formula (e.g., '[Profit] / [Sales]')",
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
            f"Field(s) not found in datasource '{ds_caption}': {', '.join(missing)}"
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
    name="tableau_add_calculated_field",
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Add a Calculated Field",
    ),
)
async def tableau_add_calculated_field(params: AddCalculatedFieldInput) -> str:
    """Add a calculated field, also a table calculation, to a datasource of a workbook.

    Table calculations (running total, rank, moving average, percent of total) use
    functions such as RUNNING_SUM, RUNNING_AVG, WINDOW_SUM, WINDOW_AVG, TOTAL, RANK,
    INDEX, FIRST, LAST, LOOKUP, SIZE and PREVIOUS_VALUE; compute_using names the
    fields they compute along.

    Args:
        params (AddCalculatedFieldInput): Contains filepath, datasource_name,
            field_name, formula, data_type and compute_using.

    Returns:
        str: One line with the field's caption and internal name, plus any warnings.
    """
    _check_formula(params.formula)
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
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

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added calculated field '{new.caption}' ({new.internal_name}).",
        *(f"Warning: {text}" for text in warnings),
    )


class ModifyCalculatedFieldInput(BaseModel):
    """Input for changing a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    field_name: str = Field(
        ...,
        description="Caption or internal name of the calculated field",
        min_length=1,
    )
    new_formula: str | None = Field(
        default=None,
        description="New Tableau calculation formula (e.g., '[Amount] / 1.07')",
        min_length=1,
    )
    new_datatype: (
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
            "only a calculated field's formula can be changed."
        )
    raise ToolFailure(f"Unknown field '{field_name}' in datasource '{ds_caption}'.")


@mcp.tool(
    name="tableau_modify_calculated_field",
    annotations=ToolAnnotations(
        title="Change a Calculated Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_modify_calculated_field(params: ModifyCalculatedFieldInput) -> str:
    """Change the formula, datatype or compute using of an existing calculated field.

    Only what is given changes; the internal name, the caption and all other settings
    stay, so sheets, formulas and filters that use the field keep working.
    compute_using names the fields a table calculation computes along; [] clears it.
    A sheet's own setting wins over it and stays. A new formula is checked as in
    tableau_add_calculated_field: references by caption or internal name, written by
    internal name. Only a change between integer and real is possible for the
    datatype. Not detected: a change of the aggregation level (e.g. [Amount] to
    SUM([Amount])). Aliases, filter values and colours that name old results aren't
    adjusted; extract values aren't touched. Fields the new formula uses may be
    missing from a sheet's dependencies.

    Args:
        params (ModifyCalculatedFieldInput): Contains filepath, datasource_name,
            field_name, new_formula, new_datatype and compute_using.

    Returns:
        str: One line with the old formula, a changed type, the compute using set or
            cleared and any warnings.

    Raises:
        ToolFailure: If there is nothing to change, a field isn't found, the field
            isn't a calculated field, the datatype can't change, the formula can't be
            resolved, or it makes the field refer to itself; the message says why.
    """
    new_formula, new_type = params.new_formula, params.new_datatype
    using = params.compute_using
    if new_formula is None and new_type is None and using is None:
        raise ToolFailure(
            "Nothing to change: give new_formula, new_datatype or compute_using."
        )
    if new_formula is not None:
        _check_formula(new_formula)
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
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
    _store_workbook(params.filepath, tree)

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


class RemoveCalculatedFieldInput(BaseModel):
    """Input for removing a calculated field."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    field_name: str = Field(
        ..., description="Name of the calculated field to remove", min_length=1
    )


@mcp.tool(
    name="tableau_remove_calculated_field",
    annotations=ToolAnnotations(
        title="Remove a Calculated Field",
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_remove_calculated_field(params: RemoveCalculatedFieldInput) -> str:
    """Remove a calculated field from a datasource.

    Only calculated fields (those with a <calculation> element) can be removed.
    Native database columns cannot be removed. A field still in use is not
    removed; the error says where it is used.

    Args:
        params (RemoveCalculatedFieldInput): Contains filepath, datasource_name, field_name.

    Returns:
        str: One line naming the removed field.

    Raises:
        ToolFailure: If the field is not found, not a calculated field or still in
            use; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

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
            )
        note = _remove_unused(tree.getroot(), ds, col)
        _store_workbook(params.filepath, tree)
        return _reply(f"Removed calculated field '{_field_label(col)}'.", note)

    raise ToolFailure(
        f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
    )
