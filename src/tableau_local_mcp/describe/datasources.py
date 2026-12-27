"""Readers of a datasource's fields and calculated fields, as data for the tools and the command."""

from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.field_columns import _datasource_fields, _field_labels
from tableau_local_mcp.formula_fields import _shown_formula
from tableau_local_mcp.formula_text import _unbracket


@dataclass(frozen=True)
class FieldInfo:
    """One field of a datasource as the user sees it."""

    # Unbracketed internal name, the key of _datasource_fields
    key: str
    # Stored name, e.g. "[Amount]"
    internal: str
    # Caption, else key
    caption: str
    # Caption, "caption [key]" when several fields share it
    label: str
    # "?" when missing
    role: str
    # "?" when missing
    datatype: str
    # A formula, bin or group
    calculated: bool
    # "" when none
    number_format: str


@dataclass(frozen=True)
class CalcInfo:
    """One calculated field, bin or group of a datasource."""

    label: str
    internal: str
    datatype: str
    # "calculated", "bin" or "group"
    kind: str
    # The field of a bin or group, by caption where it leads back; "" otherwise
    source: str
    # The formula by caption; "" for bins and groups
    formula: str
    # "size S", "size parameter P" or ""
    bin_size: str


def _format_of(col: etree._Element) -> str:
    """Return the number format of a field.

    Tableau writes the default-format attribute with a leading '*'; older workbooks may
    hold <format> children instead.

    Returns:
        The format without the leading '*', or "" when the field has none.
    """
    fmt = col.get("default-format")
    if fmt:
        return fmt.removeprefix("*")
    format_elem = col.find(".//format[@attr='numbers']")
    if format_elem is None:
        format_elem = col.find(".//format[@attr='format-string']")
    return "" if format_elem is None else format_elem.get("value", "")


def _is_calculated(col: etree._Element) -> bool:
    """Tell whether a field has a calculation (a formula, a bin or a group).

    Returns:
        True for a calculated field.
    """
    return col.get("calculation") is not None or col.find("calculation") is not None


def _read_fields(ds: etree._Element) -> list[FieldInfo]:
    """Read each field of a datasource once, as tableau_list_fields lists them.

    A field stored only as a raw connection column has the role and type Tableau
    gives it by default.

    Returns:
        The fields, in datasource order.
    """
    fields = _datasource_fields(ds)
    labels = _field_labels(fields)
    return [
        FieldInfo(
            key=key,
            internal=col.get("name") or f"[{key}]",
            caption=col.get("caption") or key,
            label=labels[key],
            role=col.get("role", "?"),
            datatype=col.get("datatype", "?"),
            calculated=_is_calculated(col),
            number_format=_format_of(col),
        )
        for key, col in fields.items()
    ]


def _field_label(col: etree._Element) -> str:
    """Return the column's caption, or its name without brackets when it has no caption."""
    caption = col.get("caption")
    if caption is not None:
        return caption
    name = col.get("name", "")
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


def _calc_columns(ds: etree._Element) -> list[etree._Element]:
    """Return the datasource's own calculated fields, bins and groups.

    The rule is the one tableau_read_workbook_structure counts by: a direct <column>
    with a calculation element or attribute.

    Returns:
        The columns, in datasource order.
    """
    return [
        col
        for col in ds.findall("column")
        if col.find("calculation") is not None or col.get("calculation") is not None
    ]


def _calc_kind(col: etree._Element) -> str:
    """Tell a bin and a group from a calculated field by the calculation's class.

    Returns:
        ``bin``, ``group`` or ``calculated``.
    """
    calc = col.find("calculation")
    cls = "" if calc is None else calc.get("class", "")
    return {"bin": "bin", "categorical-bin": "group"}.get(cls, "calculated")


def _source_caption(
    root: etree._Element, ds: etree._Element, col: etree._Element
) -> str:
    """Return the field a bin or group is made from, by caption where it leads back.

    A bin names its field in ``formula``, a group in ``column``.

    Returns:
        The field's name without the outer brackets.
    """
    calc = col.find("calculation")
    if calc is None:
        return ""
    attr = "formula" if _calc_kind(col) == "bin" else "column"
    return _unbracket(_shown_formula(root, ds, calc.get(attr, "")))


def _formula_of(col: etree._Element) -> str:
    """Return the stored formula of a calculated field.

    Returns:
        The formula of the calculation element, else the calculation attribute.
    """
    calc = col.find("calculation")
    if calc is not None:
        return calc.get("formula", calc.text or "").strip()
    return col.get("calculation", "").strip()


def _bin_size(col: etree._Element) -> str:
    """Return the size of a bin, fixed or set by a parameter.

    Returns:
        ``size S``, ``size parameter P``, or "" for a bin without size and other fields.
    """
    calc = col.find("calculation")
    if _calc_kind(col) != "bin" or calc is None:
        return ""
    if size := calc.get("size"):
        return f"size {size}"
    if size_param := calc.get("size-parameter"):
        return f"size parameter {size_param}"
    return ""


def _read_calcs(root: etree._Element, ds: etree._Element) -> list[CalcInfo]:
    """Read the datasource's own calculated fields, bins and groups.

    Labels tell apart fields with equal captions, as tableau_list_fields does.
    Formulas and sources show fields by caption where the caption leads back to the
    field, so they work as input again.

    Returns:
        The calculated fields, in datasource order.
    """
    cols = _calc_columns(ds)
    all_labels = _field_labels(_datasource_fields(ds))
    calcs: list[CalcInfo] = []
    for col in cols:
        kind = _calc_kind(col)
        calculated = kind == "calculated"
        calcs.append(
            CalcInfo(
                label=all_labels.get(
                    _unbracket(col.get("name", "")), _field_label(col)
                ),
                internal=col.get("name", ""),
                datatype=col.get("datatype", "?"),
                kind=kind,
                source="" if calculated else _source_caption(root, ds, col),
                formula=(
                    _shown_formula(root, ds, _formula_of(col)) if calculated else ""
                ),
                bin_size=_bin_size(col),
            )
        )
    return calcs
