"""The references a field gets on Tooltip, shared by the encoding and tooltip tools.

Tableau draws nothing for a dimension on Tooltip as ``[none:X:nk]``; it takes the
dimension aggregated, as ``ATTR`` (``[attr:X:nk]``, derivation ``Attribute``), ``MIN``
or ``MAX``, and an aggregated calculated dimension as ``usr:``.
"""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _field_info, _is_aggregated, _is_group
from tableau_local_mcp.formula_text import _escape_name, _unbracket

# Base prefixes that replace a dimension's none: on Tooltip
_AGGREGATED = ("attr", "usr", "min", "max")

# Base prefixes of a date part, as tableau_add_encoding reads them
_DATE_PARTS = frozenset(
    {"mn", "tmn", "yr", "tyr", "qr", "tqr", "wk", "twk", "dy", "tdy"}
)

# Kind -> (what the field is, the way that works); {label}, {datatype}, and for a bin
# {source} and {size}, are filled in
_REFUSALS: dict[str, tuple[str, str]] = {
    "bin": (
        "a bin",
        "Write its formula out in a calculated field with "
        "tableau_add_calculated_field: ATTR(FLOOR({source} / {size}) * {size}) with "
        "datatype integer, or put the bin on Detail, which splits the marks. "
        "A calculated field ATTR([{label}]) fails too.",
    ),
    "set": (
        "a set",
        "Use a calculated field ATTR([{label}]) with datatype boolean "
        "(tableau_add_calculated_field), or put the set on Detail.",
    ),
    "group": (
        "a group",
        "Use a calculated field ATTR([{label}]) with datatype {datatype} "
        "(tableau_add_calculated_field), or put the group on Detail.",
    ),
    "date part": (
        "a date part",
        "Use a calculated field (tableau_add_calculated_field), "
        "e.g. ATTR(DATETRUNC('month', [{label}])) with datatype date or "
        "ATTR(YEAR([{label}])) with datatype integer, or put the date itself on "
        "Tooltip.",
    ),
    "measure": (
        "a measure without aggregation",
        "Give the field without the none: prefix, "
        "e.g. '{label}' or 'sum:{label}:qk', and leave aggregation out or give one "
        "other than 'none'.",
    ),
}

# The bin's fix when its calculation has neither size nor size-parameter
_BIN_WITHOUT_SIZE = (
    "Put the bin on Detail, which splits the marks. "
    "A calculated field ATTR([{label}]) fails too."
)


def _is_dimension(info: dict[str, Any]) -> bool:
    """Tell whether a field is a dimension: a column, no group, its role not measure.

    Returns:
        True for a dimension, False for a measure, a set or a group.
    """
    col = info["column_elem"]
    return col.tag == "column" and not _is_group(col) and col.get("role") != "measure"


def _aggregation_off(view: etree._Element) -> bool:
    """Tell whether the sheet has aggregation switched off (Analysis > Aggregate Measures).

    Then Tableau draws a dimension on Tooltip per row, as ``none:``.

    Returns:
        True when the view's ``<aggregation>`` has value 'false' or '0'.
    """
    agg = view.find("aggregation")
    return agg is not None and agg.get("value") in ("false", "0")


def _refusal_kind(info: dict[str, Any]) -> str | None:
    """Sort a field into the kinds Tableau draws no chart with on Tooltip.

    Returns:
        'set', 'group', 'bin', 'date part' or 'measure', or None for any other field.
    """
    col = info["column_elem"]
    if col.tag == "group":
        return "set"
    if _is_group(col):
        return "group"
    if col.find("calculation[@class='bin']") is not None:
        return "bin"
    if info["base_prefix"] in _DATE_PARTS:
        return "date part"
    if col.get("role") == "measure" and info["base_prefix"] == "none":
        return "measure"
    return None


def _refusal(info: dict[str, Any]) -> str | None:
    """Say why a field can't go on Tooltip and name a way that works.

    Tableau draws no chart with a bin, a date part, a set, a group or a measure
    without aggregation on Tooltip, whatever its prefix. A bin's formula is built
    from its own source field and size (or size parameter); without either, the
    message names Detail only.

    Returns:
        The full message, or None for a field Tooltip takes.
    """
    kind = _refusal_kind(info)
    if kind is None:
        return None
    col = info["column_elem"]
    label = col.get("caption") or _unbracket(col.get("name", ""))
    what, fix = _REFUSALS[kind]
    source = size = ""
    bin_calc = col.find("calculation[@class='bin']")
    if kind == "bin" and bin_calc is not None:
        source = bin_calc.get("formula", "")
        size = bin_calc.get("size") or bin_calc.get("size-parameter") or ""
        if not size:
            fix = _BIN_WITHOUT_SIZE
    return f"'{label}' is {what}, and Tableau draws no chart with it on Tooltip. " + (
        fix.format(
            label=label,
            datatype=col.get("datatype") or "string",
            source=source,
            size=size,
        )
    )


def _attr_info(info: dict[str, Any]) -> dict[str, Any]:
    """Give a field's info the derivation of ``attr:``, which the prefix table lacks.

    Returns:
        A copy of the info with derivation 'Attribute'.
    """
    return {**info, "derivation": "Attribute"}


def _attr_note(label: str) -> str:
    """Say that a field went on Tooltip as ATTR, and what ATTR shows.

    Returns:
        One sentence naming the field.
    """
    return f"Written as ATTR({label}): shows * for several values."


def _tooltip_info(
    info: dict[str, Any], ds_name: str, view: etree._Element, aggregation: str | None
) -> tuple[dict[str, Any], list[str]]:
    """Choose the reference a field gets on Tooltip.

    A bin, a date part, a set, a group or a measure without aggregation is refused
    first, whatever its prefix, as Tableau draws no chart with it on Tooltip. A typed
    ``attr:`` is written as typed, also when aggregation is off. A dimension whose
    reference would be ``none:`` gets ``usr:`` when its formula is aggregated,
    ``min:`` / ``max:`` when ``aggregation`` asks for them, else ``attr:``. Any other
    field, and every field of a sheet with aggregation switched off, stays as it is.

    Returns:
        (the info to write on Tooltip, the reply notes).

    Raises:
        ToolFailure: For a field Tableau draws no chart with on Tooltip; the message
            says why and names a way that works.
    """
    refusal = _refusal(info)
    if refusal:
        raise ToolFailure(refusal)
    col = info["column_elem"]
    label = col.get("caption") or _unbracket(col.get("name", ""))
    if info["base_prefix"] == "attr":
        return _attr_info(info), [_attr_note(label)]
    if (
        not _is_dimension(info)
        or tuple(info["prefixes"]) != ("none",)
        or _aggregation_off(view)
    ):
        return info, []
    suffix = info["suffix"]
    if _is_aggregated(col):
        return _field_info(col, ds_name, ("usr",), suffix), []
    if aggregation in ("min", "max"):
        return _field_info(col, ds_name, (aggregation,), suffix), []
    notes = [_attr_note(label)]
    if aggregation:
        notes.append(
            f"Aggregation '{aggregation}' doesn't apply to a dimension on Tooltip; "
            "only min and max do."
        )
    return _attr_info(_field_info(col, ds_name, ("attr",), suffix)), notes


def _replaces_none(info: dict[str, Any]) -> bool:
    """Tell whether a reference on Tooltip takes the place of the field's ``none:``.

    Returns:
        True for a dimension whose base prefix is attr, usr, min or max.
    """
    return _is_dimension(info) and info["base_prefix"] in _AGGREGATED


def _forms(info: dict[str, Any], prefix: str) -> list[str]:
    """List the field's references with one prefix in every suffix, as a sheet holds them.

    Returns:
        ``[ds].[<prefix>:<name>:nk]``, ``…:ok]`` and ``…:qk]``.
    """
    ds_part = str(info["qualified_ref"])[: -len(str(info["qualified_name"]))]
    name = _unbracket(info["column_elem"].get("name", ""))
    return [
        ds_part + _escape_name(f"{prefix}:{name}:{sfx}") for sfx in ("nk", "ok", "qk")
    ]


def _none_refs(info: dict[str, Any]) -> list[str]:
    """List the field's ``none:`` references in every suffix, as a sheet holds them.

    Returns:
        ``[ds].[none:<name>:nk]``, ``…:ok]`` and ``…:qk]``.
    """
    return _forms(info, "none")


def _tooltip_placeholder(table: etree._Element, info: dict[str, Any]) -> str | None:
    """Choose the reference a tooltip-text placeholder of a field uses.

    A dimension whose reference is ``none:`` takes the field's ``attr:`` on Tooltip,
    else its only ``usr:`` / ``min:`` / ``max:`` there, whatever their suffix, as
    Tableau draws nothing for ``none:`` on Tooltip. The ``none:`` stays when that exact
    reference is on another shelf, which draws it.

    Returns:
        The reference on Tooltip, or None to keep the resolved one.
    """
    if not _is_dimension(info) or tuple(info["prefixes"]) != ("none",):
        return None
    if _on_other_shelf(table, str(info["qualified_ref"])):
        return None
    tips = list(
        dict.fromkeys(
            str(e.get("column"))
            for e in table.iterfind("panes/pane/encodings/tooltip")
            if e.get("column")
        )
    )
    attrs = [t for t in tips if t in _forms(info, "attr")]
    if attrs:
        return attrs[0]
    aggregated = {f for p in ("usr", "min", "max") for f in _forms(info, p)}
    others = [t for t in tips if t in aggregated]
    return others[0] if len(others) == 1 else None


def _on_other_shelf(table: etree._Element, ref: str) -> bool:
    """Tell whether a reference is on a shelf of the sheet other than Tooltip.

    Rows, Columns, Pages and every encoding but Tooltip, in all panes, count;
    filters don't.

    Returns:
        True when one of them holds the reference.
    """
    for shelf in ("rows", "cols", "pages"):
        elem = table.find(shelf)
        if elem is not None and ref in "".join(str(t) for t in elem.itertext()):
            return True
    return any(
        enc.get("column") == ref
        for enc in table.iterfind("panes/pane/encodings/*")
        if enc.tag != "tooltip"
    )


def _swap_placeholder(table: etree._Element, old: str, new: str) -> bool:
    """Replace the placeholder ``<old>`` by ``<new>`` in the sheet's custom tooltip text.

    Runs that start with ``<Sheet`` (a sheet shown in the tooltip) stay as they are.

    Returns:
        True when a run changed.
    """
    changed = False
    for run in table.iterfind("panes/pane/customized-tooltip//run"):
        text = run.text or ""
        if text.startswith("<Sheet") or f"<{old}>" not in text:
            continue
        run.text = text.replace(f"<{old}>", f"<{new}>")
        changed = True
    return changed
