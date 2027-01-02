"""Resolve the fields a filter or highlight action is given."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.action_xml import _side_datasource
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.replies import _FIELD_NAMES_HINT

# Date part derivations a highlight can name; Tableau writes them as MONTH(Order Date)
_DATE_PARTS = ("Year", "Quarter", "Month", "Week", "Day")


def _mapping_pairs(
    root: etree._Element,
    field_mappings: dict[Any, Any],
    sources: list[str],
    targets: list[str],
) -> tuple[list[tuple[str, str]], list[str]]:
    """Resolve field mappings to (source, target) qualified refs.

    Source fields are looked up in the datasource of the source sheets, target
    fields in that of the target sheets. A field may name its datasource, as in
    ``[federated.a].[none:Region:nk]``; it must be the one of its side.

    Returns:
        (the pairs, the source fields' captions — their name when they have none),
        both in input order.

    Raises:
        ToolFailure: If a key or value is no string, a field is unknown or a set,
            names an unknown or the other datasource, or has an unknown prefix; the
            message says why. `_side_datasource` raises it for sheets of one side on
            different datasources.
    """
    for key, value in field_mappings.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ToolFailure(
                f"field_mappings must map field names to field names;"
                f" got {key!r}: {value!r}."
            )
    src_ds, src_name = _side_datasource(root, sources)
    tgt_ds, tgt_name = _side_datasource(root, targets)
    pairs: list[tuple[str, str]] = []
    captions: list[str] = []
    for source_field, target_field in field_mappings.items():
        source = _resolve_sheet_field(
            root, source_field, src_ds, data_source_parameter=False
        )
        if source is None:
            raise ToolFailure(
                f"Field '{source_field}' not found in datasource '{src_name}'."
                f" {_FIELD_NAMES_HINT}"
            )
        target = _resolve_sheet_field(
            root, target_field, tgt_ds, data_source_parameter=False
        )
        if target is None:
            raise ToolFailure(
                f"Field '{target_field}' not found in datasource '{tgt_name}'."
                f" {_FIELD_NAMES_HINT}"
            )
        for info in (source, target):
            if info["column_elem"].tag == "group":
                label = info["column_elem"].get("caption") or info["internal_name"]
                raise ToolFailure(
                    f"'{label}' is a set; an action maps fields. "
                    "Map the field the set is built on."
                )
        pairs.append((source["qualified_ref"], target["qualified_ref"]))
        captions.append(source["column_elem"].get("caption") or source["internal_name"])
    return pairs, captions


def _highlight_captions(
    root: etree._Element, fields: list[str], sources: list[str], targets: list[str]
) -> tuple[list[str], list[str]]:
    """Resolve the fields of a highlight to the captions Tableau writes; return (captions, notes).

    Fields are looked up in the datasource of the source sheets. A field's caption, or
    its name without one, is written; a date only as a date part, e.g. ``MONTH(Order
    Date)`` for ``mn:Order Date:ok``. Tableau splits ``field-captions`` at commas, so a
    caption with one cannot be written. A note names each field that no source or
    target sheet has in its view, by caption, in whatever datasource the sheet uses.

    Returns:
        The captions without duplicates, in input order, and the notes.

    Raises:
        ToolFailure: If a field is unknown, a set, a measure, a date that is no date
            part, or its caption has a comma; `_side_datasource` raises it for source
            sheets on different datasources.
    """
    ds, ds_name = _side_datasource(root, sources)
    worksheets = {
        ws.get("name", ""): ws for ws in root.findall("./worksheets/worksheet")
    }
    # A highlight matches fields by caption, so sheets on other datasources count too
    used = {
        col.get("caption") or str(col.get("name", ""))[1:-1]
        for name in sources + targets
        if name in worksheets
        for col in worksheets[name].findall("table/view/datasource-dependencies/column")
    }
    captions: list[str] = []
    notes: list[str] = []
    for field in fields:
        info = _resolve_sheet_field(root, field, ds, data_source_parameter=False)
        if info is None:
            raise ToolFailure(
                f"Field '{field}' not found in datasource '{ds_name}'."
                f" {_FIELD_NAMES_HINT}"
            )
        col = info["column_elem"]
        label = col.get("caption") or info["internal_name"]
        if col.tag == "group":
            raise ToolFailure(
                f"'{label}' is a set; a highlight uses fields. "
                "Use the field the set is built on."
            )
        if col.get("role") == "measure":
            raise ToolFailure(f"'{label}' is a measure; a highlight uses dimensions.")
        if "," in label:
            raise ToolFailure(
                f"'{label}' has a comma in its caption, so a highlight cannot name it."
                " Leave it out of highlight_fields, or omit highlight_fields for all"
                " shared fields; rename it only if the user asks."
            )
        caption = label
        if col.get("datatype") in ("date", "datetime"):
            if info["derivation"] not in _DATE_PARTS:
                raise ToolFailure(
                    f"'{field}' is a date; give a date part such as mn:{label}:ok."
                )
            caption = f"{info['derivation'].upper()}({label})"
        if caption in captions:
            continue
        captions.append(caption)
        if label not in used:
            notes.append(
                f"No source or target sheet uses '{label}', so the highlight has"
                " no effect there yet."
            )
    return captions, list(dict.fromkeys(notes))
