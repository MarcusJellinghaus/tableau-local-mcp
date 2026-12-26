"""MCP tool that traces where a field is used across a workbook."""

import os
from urllib.parse import unquote

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.action_xml import _ACTION_TAGS
from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.xml_helpers import _own_columns
from tableau_local_mcp.xml_order import _SORT_TAGS


class FieldDependenciesInput(BaseModel):
    """Input for analyzing field dependencies."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    field_name: str = Field(
        ...,
        description="Field name to trace dependencies for (e.g., 'Sales', 'Profit Ratio'). Matches against caption or internal name.",
        min_length=1,
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The path unchanged.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_get_field_dependencies",
    annotations=ToolAnnotations(
        title="Trace Field Dependencies",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_get_field_dependencies(params: FieldDependenciesInput) -> str:
    """Analyze where a specific field is used across the entire workbook.

    Traces a field through: worksheet shelves (rows, columns), encodings
    (color, size, label, detail, tooltip), filters, sorts, calculated field
    formulas (fields that reference this field), sets, parameters, and
    actions (filter, highlight, URL, go-to-sheet, parameter and set actions,
    also those of a datasource).

    Useful for impact analysis before renaming or removing a field.

    Args:
        params: Contains filepath and field_name to trace.

    Returns:
        str: Markdown report showing everywhere the field appears.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        field = params.field_name
        field_lower = field.lower()

        lines = [f"# Field Dependencies: `{field}`\n"]
        lines.append(f"**Workbook:** `{os.path.basename(params.filepath)}`\n")

        # Build a map of internal name <-> caption for matching
        field_variants = set()
        field_variants.add(field)
        field_variants.add(field_lower)

        for ds in root.findall(".//datasource"):
            for col in ds.findall(".//column"):
                caption = col.get("caption", "")
                name = col.get("name", "")
                if (
                    caption.lower() == field_lower
                    or name.lower() == field_lower
                    or field_lower in name.lower()
                    or field_lower in caption.lower()
                ):
                    field_variants.add(name)
                    field_variants.add(name.lower())
                    if caption:
                        field_variants.add(caption)
                        field_variants.add(caption.lower())
                    if name.startswith("[") and name.endswith("]"):
                        field_variants.add(name[1:-1])
                        field_variants.add(name[1:-1].lower())

        def _text_contains_field(text: str) -> bool:
            if not text:
                return False
            text_lower = text.lower()
            return any(v.lower() in text_lower for v in field_variants)

        # --- Worksheets ---
        ws_refs = []
        for ws in root.findall(".//worksheet"):
            ws_name = ws.get("name", "unnamed")
            usages = []

            table = ws.find(".//table")
            if table is None:
                continue

            rows = table.find("rows")
            if rows is not None and rows.text and _text_contains_field(rows.text):
                usages.append("Rows shelf")
            cols = table.find("cols")
            if cols is not None and cols.text and _text_contains_field(cols.text):
                usages.append("Columns shelf")
            pages = table.find("pages")
            if pages is not None and pages.text and _text_contains_field(pages.text):
                usages.append("Pages shelf")

            # Encoding element -> shelf name: <text> is the Label shelf, <lod> Detail;
            # both only inside <encodings>, as <text> is also a common tag elsewhere
            for enc_path, shelf in (
                ("color", "Color"),
                ("size", "Size"),
                ("shape", "Shape"),
                ("label", "Label"),
                ("encodings/text", "Label"),
                ("detail", "Detail"),
                ("encodings/lod", "Detail"),
                ("tooltip", "Tooltip"),
                ("path", "Path"),
            ):
                for enc in table.findall(f".//{enc_path}"):
                    col_attr = enc.get("column", "")
                    if _text_contains_field(col_attr):
                        usages.append(f"{shelf} encoding")
                        break
                    for child in enc.iter():
                        for attr_val in child.attrib.values():
                            if _text_contains_field(str(attr_val)):
                                usages.append(f"{shelf} encoding")
                                break

            for filt in table.findall(".//filter"):
                col_attr = filt.get("column", "")
                if _text_contains_field(col_attr):
                    usages.append("Filter")

            for sort in table.iter(*_SORT_TAGS):
                if _text_contains_field(sort.get("column", "")) or _text_contains_field(
                    sort.get("using", "")
                ):
                    usages.append("Sort")

            if usages:
                usages = list(dict.fromkeys(usages))
                ws_refs.append((ws_name, usages))

        if ws_refs:
            lines.append("## Worksheet Usage\n")
            for ws_name, usages in ws_refs:
                lines.append(f"- **{ws_name}:** {', '.join(usages)}")
            lines.append("")

        # --- Calculated fields that reference this field ---
        calc_refs = []
        for ds in root.findall(".//datasource"):
            ds_caption = ds.get("caption", ds.get("name", ""))
            if ds.get("name") == "Parameters":
                continue
            for col in _own_columns(ds):
                calc = col.find("calculation")
                formula = ""
                if calc is not None:
                    # A group's categorical-bin calculation has no formula;
                    # its column attribute names the grouped field.
                    formula = calc.get("formula") or calc.get("column", "")
                elif col.get("calculation"):
                    formula = col.get("calculation", "")
                if formula and _text_contains_field(formula):
                    calc_name = col.get("caption", col.get("name", "?"))
                    if calc_name.lower() != field_lower:
                        calc_refs.append((ds_caption, calc_name, formula.strip()))

        if calc_refs:
            lines.append("## Referenced in Calculated Fields\n")
            for ds_cap, calc_name, formula in calc_refs:
                lines.append(f"- **{calc_name}** ({ds_cap})")
                lines.append(
                    f"  `{formula[:200]}{'...' if len(formula) > 200 else ''}`"
                )
            lines.append("")

        # --- Sets referencing this field ---
        set_refs = []
        for ds in root.findall(".//datasource"):
            ds_caption = ds.get("caption", ds.get("name", ""))
            for group in ds.findall(".//group"):
                for gf in group.iter():
                    for attr_val in gf.attrib.values():
                        if _text_contains_field(str(attr_val)):
                            set_refs.append(
                                (
                                    ds_caption,
                                    group.get("caption", group.get("name", "?")),
                                )
                            )
                            break

        if set_refs:
            lines.append("## Referenced in Sets/Groups\n")
            for ds_cap, set_name in set_refs:
                lines.append(f"- **{set_name}** ({ds_cap})")
            lines.append("")

        # --- Actions referencing this field ---
        # Field mappings name their target field percent-encoded in the
        # <link> expression (Order%20Date), so attribute text is decoded first.
        # root.iter, not _workbook_actions: actions inside a datasource count too,
        # so a field only they use isn't reported as unused.
        action_refs = []
        for action in root.iter(*_ACTION_TAGS):
            for elem in action.iter():
                for attr_val in elem.attrib.values():
                    if _text_contains_field(unquote(str(attr_val))):
                        action_refs.append(
                            action.get("caption", action.get("name", "?"))
                        )
                        break

        if action_refs:
            lines.append("## Referenced in Actions\n")
            for a_name in dict.fromkeys(action_refs):
                lines.append(f"- **{a_name}**")
            lines.append("")

        total = len(ws_refs) + len(calc_refs) + len(set_refs) + len(action_refs)
        if total == 0:
            lines.append(
                "_No references found for this field. It may be unused, or the name may not match exactly._\n"
            )
            lines.append(
                "**Tip:** Try using the internal Tableau name (e.g., `[Field Name]`) or check spelling."
            )
        else:
            lines.append(f"---\n**Total references:** {total} locations")

        return "\n".join(lines)

    except Exception as e:
        return f"Error tracing dependencies: {type(e).__name__}: {e}"
