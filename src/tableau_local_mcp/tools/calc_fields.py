"""MCP tools that list, add, change and remove calculated fields in a datasource."""

from typing import Literal

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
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
from tableau_local_mcp.formula_text import _escape_name, _is_name_chain
from tableau_local_mcp.models_common import DatasourceSelector, WorkbookPath
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.xml_helpers import (
    _check_formula,
    _dependency_copies,
    _find_datasource,
    _own_columns,
)
from tableau_local_mcp.xml_order import _insert_in_ds_order


def _field_label(col: etree._Element) -> str:
    """Return the column's caption, or its name without brackets when it has no caption."""
    caption = col.get("caption")
    if caption is not None:
        return caption
    name = col.get("name", "")
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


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
    """List all calculated fields and their formulas in a datasource.

    Args:
        params (DatasourceSelector): Contains filepath and optional datasource_name.

    Returns:
        str: Markdown list of calculated fields with their Tableau formulas.
    """
    tree = _parse_workbook(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)

    calcs = []
    for col in ds.findall("column"):
        calc_elem = col.find("calculation")
        calc_attr = col.get("calculation")
        if calc_elem is not None or calc_attr:
            name = col.get("caption", col.get("name", "?"))
            formula = ""
            if calc_elem is not None:
                formula = calc_elem.get("formula", calc_elem.text or "")
            elif calc_attr:
                formula = calc_attr
            dtype = col.get("datatype", "?")
            shown = _shown_formula(tree.getroot(), ds, formula.strip())
            calcs.append((name, dtype, shown))

    if not calcs:
        return f"No calculated fields found in datasource '{ds_caption}'."

    lines = [f"# Calculated Fields in '{ds_caption}'\n"]
    for name, dtype, formula in calcs:
        lines.append(f"### {name}")
        lines.append(f"- **Type:** {dtype}")
        lines.append(f"- **Formula:** `{formula}`\n")

    lines.append(f"**Total calculated fields:** {len(calcs)}")
    return "\n".join(lines)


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
    datatype: str = Field(
        default="real",
        description="Data type: 'string', 'integer', 'real', 'boolean', 'date', 'datetime'",
    )

    @field_validator("datatype")
    @classmethod
    def validate_datatype(cls, v: str) -> str:
        """Check that the datatype is one Tableau supports for calculated fields.

        Returns:
            The unchanged datatype.

        Raises:
            ValueError: If the datatype is not allowed.
        """
        allowed = {"string", "integer", "real", "boolean", "date", "datetime"}
        if v not in allowed:
            raise ValueError(f"datatype must be one of: {', '.join(sorted(allowed))}")
        return v


@mcp.tool(
    name="tableau_add_calculated_field",
    annotations=ToolAnnotations(
        title="Add a Calculated Field",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_add_calculated_field(params: AddCalculatedFieldInput) -> str:
    """Add a new calculated field to a datasource in a Tableau workbook.

    The field is injected into the TWB XML as a <column> element with a nested
    <calculation> element. You must call tableau_save_workbook afterwards to
    persist the change to disk.

    Args:
        params (AddCalculatedFieldInput): Contains filepath, datasource_name,
            field_name, formula, and datatype.

    Returns:
        str: Confirmation message with the field details.
    """
    _check_formula(params.formula)
    tree = _parse_workbook_for_edit(params.filepath)
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    new = _prepare_new_field(
        tree.getroot(), ds, ds_caption, params.field_name, params.formula
    )

    # Create the <column> element
    col_elem = _insert_in_ds_order(ds, "column")
    col_elem.set("caption", new.caption)
    col_elem.set("datatype", params.datatype)
    col_elem.set("name", new.internal_name)
    col_elem.set(
        "role", "measure" if params.datatype in ("integer", "real") else "dimension"
    )
    col_elem.set(
        "type",
        "quantitative" if params.datatype in ("integer", "real") else "nominal",
    )

    # Create the nested <calculation> element
    calc_elem = etree.SubElement(col_elem, "calculation")
    calc_elem.set("class", "tableau")
    calc_elem.set("formula", new.formula)

    # Update cache
    _store_workbook(params.filepath, tree)

    warnings = "".join(f"- **Warning:** {text}\n" for text in new.warnings)
    return (
        f"Successfully added calculated field to datasource '{ds_caption}':\n\n"
        f"- **Name:** {new.caption}\n"
        f"- **Internal:** `{new.internal_name}`\n"
        f"- **Formula:** `{new.formula}`\n"
        f"- **Type:** {params.datatype}\n"
        f"{warnings}\n"
        f"**Important:** Call `tableau_save_workbook` to persist this change to disk."
    )


class ModifyCalculatedFieldInput(BaseModel):
    """Input for changing the formula of a calculated field."""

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
    new_formula: str = Field(
        ...,
        description="New Tableau calculation formula (e.g., '[Amount] / 1.07')",
        min_length=1,
    )
    new_datatype: (
        Literal["string", "integer", "real", "boolean", "date", "datetime"] | None
    ) = Field(
        default=None,
        description="If omitted, the type stays. Only integer <-> real can change.",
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
        title="Change a Calculated Field's Formula",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_modify_calculated_field(params: ModifyCalculatedFieldInput) -> str:
    """Change the formula of an existing calculated field, and perhaps its datatype.

    Only the formula and, if given, the datatype change; the internal name, the caption
    and all other settings stay, so sheets, formulas and filters that use the field
    keep working. The formula is checked as in tableau_add_calculated_field: references
    by caption or internal name, written by internal name. Only a change between
    integer and real is possible for the datatype. Not detected: a change of the
    aggregation level (e.g. [Amount] to SUM([Amount])). Aliases, filter values and
    colours that name old results aren't adjusted; extract values aren't touched.
    Fields the new formula uses may be missing from a sheet's dependencies. Call
    tableau_save_workbook afterwards to persist.

    Args:
        params (ModifyCalculatedFieldInput): Contains filepath, datasource_name,
            field_name, new_formula and new_datatype.

    Returns:
        str: The old and new formula, the type and any warnings.

    Raises:
        ToolFailure: If the field isn't found or isn't a calculated field, the
            datatype can't change, the formula can't be resolved, or it makes the
            field refer to itself; the message says why.
    """
    _check_formula(params.new_formula)
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ds, ds_caption = _find_datasource(tree, params.datasource_name)
    field = _find_calculated_field(ds, params.field_name, ds_caption)
    col = field.elem
    calc = col.findall("calculation")[0]  # _is_calculated_field checked it is there

    current = col.get("datatype", "")
    new_type = params.new_datatype
    if new_type not in (None, current) and {current, new_type} != {"integer", "real"}:
        raise ToolFailure(
            f"'{field.caption}' is {current}; only a change between integer and real "
            f"is possible. To make it {new_type}: if the field isn't used, remove it "
            "and add it again; if it is used, add a new field and swap it in."
        )

    old_shown = _shown_formula(root, ds, calc.get("formula", ""))
    resolved, warnings = _resolve_formula(root, ds, params.new_formula)
    chain = _self_reference_chain(root, ds, col.get("name", ""), resolved)
    if chain is not None:
        raise ToolFailure(
            f"'{field.caption}' can't refer to itself: {' → '.join(chain)}."
        )
    calc.set("formula", resolved)
    if new_type is not None:
        col.set("datatype", new_type)
    # Copies differ on purpose in other settings: only formula and datatype follow
    for copy in _dependency_copies(root, ds.get("name", ""), col.get("name", "")):
        copy_calc = copy.find("calculation")
        if copy_calc is not None:
            copy_calc.set("formula", resolved)
        if new_type is not None:
            copy.set("datatype", new_type)
    _store_workbook(params.filepath, tree)

    shown_type = current if new_type in (None, current) else f"{current} → {new_type}"
    warning_lines = "".join(f"- **Warning:** {text}\n" for text in warnings)
    return (
        f"Changed calculated field '{field.caption}' in datasource '{ds_caption}':\n\n"
        f"- **Internal:** `{field.name}`\n"
        f"- **Old formula:** `{old_shown}`\n"
        f"- **New formula:** `{_shown_formula(root, ds, resolved)}`\n"
        f"- **Type:** {shown_type}\n"
        f"{warning_lines}\n"
        f"**Important:** Call `tableau_save_workbook` to persist this change to disk."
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
    Native database columns cannot be removed. Call tableau_save_workbook
    afterwards to persist.

    Args:
        params (RemoveCalculatedFieldInput): Contains filepath, datasource_name, field_name.

    Returns:
        str: Confirmation message.

    Raises:
        ToolFailure: If the field is not found or not a calculated field; the message
            says why.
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
        ds.remove(col)
        _store_workbook(params.filepath, tree)
        return (
            f"Removed calculated field '{params.field_name}' from '{ds_caption}'.\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )

    raise ToolFailure(
        f"Field '{params.field_name}' not found in datasource '{ds_caption}'."
    )
