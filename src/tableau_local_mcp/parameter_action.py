"""The change-parameter action: which value of the source sheets feeds a parameter."""

from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.action_xml import _add_params, _side_datasource
from tableau_local_mcp.field_lookup import _is_aggregated
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.field_refs import _resolve_sheet_field, _stored_parts
from tableau_local_mcp.field_uses import _attr_chains, _measure_values
from tableau_local_mcp.formula_text import _escape_name
from tableau_local_mcp.replies import _FIELD_NAMES_HINT
from tableau_local_mcp.xml_helpers import _parameter_column

# Aggregation word as the tools take it -> the action's agg-type
_AGG_TYPES = {
    "sum": "sum",
    "avg": "average",
    "min": "min",
    "max": "max",
    "count": "count",
    "countd": "count-d",
    "median": "median",
    "none": "attr",
}

# Derivation of a column instance -> the aggregation word left out means
_DERIVATION_WORDS = {
    "Sum": "sum",
    "Avg": "avg",
    "Min": "min",
    "Max": "max",
    "Count": "count",
    "CountD": "countd",
    "Median": "median",
    "None": "none",
    "User": "none",
    "Attribute": "none",
}

# Column datatype -> the kind of value it holds
_KINDS = {
    "integer": "a number",
    "real": "a number",
    "string": "text",
    "boolean": "true/false",
    "date": "a date",
    "datetime": "a date",
}

# The value Tableau writes with "do-nothing"; none for true/false and dates
_CLEAR_VALUES = {"text": "s:LROOT:", "a number": "r:::1"}


@dataclass(frozen=True)
class _ParameterSource:
    """What a change-parameter action reads and which parameter it sets."""

    source_field: str
    target_parameter: str
    agg_type: str
    clear_value: str | None


def _sheet_refs(
    root: etree._Element,
    ws: etree._Element,
    ds: etree._Element,
    column: str,
    instances: dict[tuple[str, str], tuple[str, str]],
) -> dict[str, str]:
    """Find the forms in which a sheet shows a field.

    The field counts on Rows, Columns, the marks card and as a measure shown through
    Measure Values, but not in a filter alone.

    Returns:
        Instance (or field) name on the sheet -> its derivation, in file order.
    """
    ds_name = ds.get("name", "")
    shelves = [
        *ws.findall("./table/rows"),
        *ws.findall("./table/cols"),
        *ws.findall("./table/panes/pane/encodings/*"),
    ]
    found = [_stored_parts(root, ds, chain) for chain in _attr_chains(shelves)]
    names = [name for owner, name in found if owner is ds]
    names += [name for owner, name in _measure_values(root, ws) if owner == ds_name]
    refs: dict[str, str] = {}
    for name in names:
        used, derivation = instances.get((ds_name, name), (name, "None"))
        if used == column:
            refs[name] = derivation
    return refs


def _common_ref(
    field_name: str, per_sheet: dict[str, dict[str, str]]
) -> tuple[str, str]:
    """Find the one form of the field that every source sheet shows.

    Returns:
        (name on the sheets, derivation).

    Raises:
        ToolFailure: If a sheet does not show the field, or the sheets have not
            exactly one form in common; the message names the sheets.
    """
    missing = [sheet for sheet, refs in per_sheet.items() if not refs]
    if missing:
        raise ToolFailure(
            f"Field '{field_name}' is not on Rows, Columns or the marks card of:"
            f" {', '.join(missing)}. The action takes its value from every source"
            " sheet. Add it with modify_shelves or add_mark_property."
        )
    first, *others = per_sheet.values()
    common = [name for name in first if all(name in refs for refs in others)]
    if len(common) != 1:
        forms = ", ".join(
            f"{sheet} ({', '.join(name[1:-1] for name in refs)})"
            for sheet, refs in per_sheet.items()
        )
        raise ToolFailure(
            f"The source sheets don't share one form of '{field_name}': {forms}."
            " Give the form as field_name or change the sheets."
        )
    return common[0], first[common[0]]


def _parameter_source(
    root: etree._Element,
    sources: list[str],
    parameter_name: str,
    field_name: str,
    aggregation: str | None,
) -> _ParameterSource:
    """Check the inputs of a change-parameter action; the workbook stays unchanged.

    A plain field name matches the sheets' use of the field in any aggregation, a
    ``prefix:name:suffix`` only that form. Without ``aggregation`` it is the one of
    that use. The result of the aggregation must have the parameter's type.

    Returns:
        What the action is written from.

    Raises:
        ToolFailure: If the parameter, field or aggregation is unknown, the field is
            a set or a date part, the source sheets don't show one form of it, or
            the types don't fit; the message says why.
    """
    _, parameter = _parameter_column(root, parameter_name)
    ds, ds_name = _side_datasource(root, sources)
    info = _resolve_sheet_field(root, field_name, ds, data_source_parameter=False)
    if info is None:
        raise ToolFailure(
            f"Field '{field_name}' not found in datasource '{ds_name}'."
            f" {_FIELD_NAMES_HINT}"
        )
    column = info["column_elem"]
    label = column.get("caption") or info["internal_name"]
    if column.tag == "group":
        raise ToolFailure(
            f"'{label}' is a set; a parameter action takes a field. "
            "Use the field the set is built on."
        )
    if aggregation is not None and aggregation.lower() not in _AGG_TYPES:
        raise ToolFailure(
            f"Unknown aggregation '{aggregation}'. Use: {', '.join(_AGG_TYPES)}."
        )

    worksheets = {
        ws.get("name", ""): ws for ws in root.findall("./worksheets/worksheet")
    }
    instances = _instance_columns(root)
    per_sheet: dict[str, dict[str, str]] = {}
    for sheet in sources:
        refs = _sheet_refs(
            root, worksheets[sheet], ds, column.get("name", ""), instances
        )
        if info["explicit"]:
            refs = {n: d for n, d in refs.items() if n == info["qualified_name"]}
        per_sheet[sheet] = refs
    name, derivation = _common_ref(field_name, per_sheet)

    datatype = column.get("datatype", "")
    default = _DERIVATION_WORDS.get(derivation)
    if derivation.endswith("-Trunc"):
        default = "none"
    if default is None and datatype in ("date", "datetime"):
        raise ToolFailure(
            f"The sheets show a date part of '{label}', which can't feed a parameter."
            " Use the whole date or a date truncation."
        )
    word = aggregation.lower() if aggregation is not None else default
    if word is None:
        raise ToolFailure(
            f"The sheets show '{label}' as {derivation}, which a parameter action"
            " can't use. Give an aggregation."
        )
    if word != "none" and _is_aggregated(column):
        raise ToolFailure(
            f"'{label}' is already aggregated; leave aggregation out or give 'none'."
        )

    kind = _KINDS.get(datatype, datatype)
    if word in ("sum", "avg", "median") and kind != "a number":
        raise ToolFailure(f"{word} needs a number field; '{label}' holds {kind}.")
    result = "a number" if word in ("count", "countd") else kind
    wanted = _KINDS.get(parameter.get("datatype", ""), "")
    if result != wanted:
        hint = " A count or countd gives a number." if wanted == "a number" else ""
        raise ToolFailure(
            f"'{label}' with aggregation {word} gives {result}, but parameter"
            f" '{parameter.get('caption', parameter_name)}' takes {wanted}.{hint}"
        )
    return _ParameterSource(
        source_field=f"{_escape_name(ds_name)}.{name}",
        target_parameter=f"[Parameters].{parameter.get('name', '')}",
        agg_type=_AGG_TYPES[word],
        clear_value=_CLEAR_VALUES.get(wanted),
    )


def _write_parameter_action(action: etree._Element, spec: _ParameterSource) -> None:
    """Append the children of an ``<edit-parameter-action>`` that follow its source."""
    etree.SubElement(action, "agg-type", type=spec.agg_type)
    clear = etree.SubElement(action, "clear-option", type="do-nothing")
    if spec.clear_value is not None:
        clear.set("value", spec.clear_value)
    _add_params(
        action,
        [
            ("source-field", spec.source_field),
            ("target-parameter", spec.target_parameter),
        ],
    )
