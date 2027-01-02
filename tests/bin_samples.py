"""A workbook with a bin on Amount, and the helpers that read its filters."""

from pathlib import Path

from schema_cases.schema_case import BASE_TWB
from set_samples import cached, with_sales

NAME = "Size"
INSTANCE = f"[none:{NAME}:ok]"
REF = f"[federated.sales].{INSTANCE}"

_PARAMETER = (
    "<datasource hasconnection='false' inline='true' name='Parameters' version='26.3'>\n"
    "      <aliases enabled='yes' />\n"
    "      <column caption='Step' datatype='integer' name='[Parameter 2]' "
    "param-domain-type='any' role='measure' type='quantitative' value='10'>"
    "<calculation class='tableau' formula='10' /></column>\n"
)
_PARAMETERS_OPEN = (
    "<datasource hasconnection='false' inline='true' name='Parameters' version='26.3'>\n"
    "      <aliases enabled='yes' />\n"
)


def bin_column(
    size: str | None = "500",
    *,
    peg: str | None = "0",
    parameter: bool = False,
    datatype: str = "integer",
) -> str:
    """Return the column of the bin ``Size`` on Amount; None leaves an attribute out."""
    attrs = "".join(
        f" {key}='{value}'"
        for key, value in (
            ("peg", peg),
            ("size", size),
            ("size-parameter", "[Parameters].[Parameter 2]" if parameter else None),
        )
        if value is not None
    )
    return (
        f"<column caption='{NAME}' datatype='{datatype}' name='[{NAME}]' "
        "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
        f"formula='[Amount]'{attrs} /></column>"
    )


def binned(column: str | None = None) -> str:
    """Return ``BASE_TWB`` with the parameter ``Step`` and the bin ``Size``."""
    assert BASE_TWB.count(_PARAMETERS_OPEN) == 1
    twb = BASE_TWB.replace(_PARAMETERS_OPEN, _PARAMETER)
    return with_sales(bin_column() if column is None else column, twb=twb)


def filters(path: Path, sheet: str = "Sheet 1") -> list[str]:
    """Return the ``member`` attributes of the sheet's filters, in order."""
    return [
        str(member.get("member"))
        for member in cached(path)
        .getroot()
        .iterfind(f"./worksheets/worksheet[@name='{sheet}']//filter//groupfilter")
        if member.get("member") is not None
    ]
