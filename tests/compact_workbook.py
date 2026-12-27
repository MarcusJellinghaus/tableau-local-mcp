"""A synthetic workbook large enough to test the size of the reading tools' replies."""

import asyncio
from pathlib import Path
from typing import Any

from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)

# Fields beside the calculated ones and the numbered fields
FIXED_FIELDS = ("Amount", "Region", "Order Date")
# The bin and the group, counted among the fields
EXTRA_FIELDS = 2
MEMBERS = 12


def _quoted_value(text: str) -> str:
    return f"&quot;{text}&quot;"


def _columns(fields: int, calcs: int) -> str:
    numbered = "".join(
        f"<column caption='Field Number {i}' datatype='real' name='[Field Number {i}]' "
        "role='measure' type='quantitative' />"
        for i in range(fields - len(FIXED_FIELDS))
    )
    calculated = "".join(
        f"<column caption='Calc {i}' datatype='real' name='[Calculation_{i}]' "
        + ("default-format='*0.0%' " if i % 4 == 0 else "")
        + "role='measure' type='quantitative'>"
        f"<calculation class='tableau' formula='[Amount] * {i}' /></column>"
        for i in range(calcs)
    )
    group = "".join(
        f"<bin value='{_quoted_value(f'R{i}')}'><value>{_quoted_value(f'R{i}')}</value></bin>"
        for i in range(2)
    )
    return (
        "<column caption='Amount' datatype='real' default-format='*#,##0' "
        "name='[Amount]' role='measure' type='quantitative' />"
        "<column caption='Region' datatype='string' name='[Region]' role='dimension' "
        "type='nominal' />"
        "<column caption='Order Date' datatype='date' name='[Order Date]' "
        "role='dimension' type='ordinal' />"
        f"{numbered}{calculated}"
        "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
        "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
        "formula='[Amount]' peg='0' size-parameter='[Parameters].[Parameter 1]' />"
        "</column>"
        "<column caption='Region (group)' datatype='string' name='[Region (group)]' "
        "role='dimension' type='nominal'>"
        "<calculation class='categorical-bin' column='[Region]' new-bin='true'>"
        f"{group}</calculation></column>"
    )


def _sets() -> str:
    members = "".join(
        f"<groupfilter function='member' level='[Region]' member='{_quoted_value(f'R{i}')}' />"
        for i in range(MEMBERS)
    )
    return (
        "<group caption='Manual Regions' name='[Manual Regions]' name-style='unqualified' "
        "user:ui-builder='filter-group'><groupfilter function='union' "
        f"user:ui-marker='filter-group'>{members}</groupfilter></group>"
        "<group caption='Top Regions' name='[Top Regions]' name-style='unqualified' "
        "user:ui-builder='filter-group'>"
        "<groupfilter count='5' end='top' function='end' units='records'>"
        "<groupfilter direction='DESC' expression='SUM([Amount])' function='order'>"
        "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
        "</groupfilter></group>"
    )


def _parameters() -> str:
    values = "".join(
        f"<member value='{_quoted_value(f'R{i}')}' />" for i in range(MEMBERS)
    )
    return (
        "<column caption='Bin Size' datatype='integer' name='[Parameter 1]' "
        "param-domain-type='range' role='measure' type='quantitative' value='10'>"
        "<calculation class='tableau' formula='10' />"
        "<range granularity='1' max='100' min='0' /></column>"
        "<column caption='Pick Region' datatype='string' name='[Parameter 2]' "
        "param-domain-type='list' role='measure' type='nominal' "
        f"value='{_quoted_value('R0')}'>"
        f"<calculation class='tableau' formula='{_quoted_value('R0')}' />"
        f"<members>{values}</members></column>"
    )


def _workbook(fields: int, calcs: int) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n"
        "<workbook original-version='26.3' source-build='0.0.0 (0000.0.0.0)' "
        "source-platform='win' version='26.3' "
        "xmlns:user='http://www.tableausoftware.com/xml/user'>"
        "<document-format-change-manifest><ManifestByVersion />"
        "</document-format-change-manifest><datasources>"
        "<datasource hasconnection='false' inline='true' name='Parameters' "
        f"version='26.3'>{_parameters()}</datasource>"
        "<datasource caption='Sales' inline='true' name='federated.sales' "
        f"version='26.3'>{_columns(fields, calcs)}{_sets()}</datasource>"
        "</datasources><worksheets /><windows /></workbook>\n"
    )


def build_compact_workbook(
    path: Path, fields: int = 203, calcs: int = 40, sheets: int = 10
) -> Path:
    """Write the workbook to ``path`` and add ``sheets`` worksheets through the tool.

    Datasource "Sales" holds ``fields`` plain fields (Amount, Region, Order Date and
    "Field Number <i>"), ``calcs`` calculated measures "Calc <i>" (every fourth with a
    default format), a bin of Amount and a group of Region, a manual set of 12 regions
    and a Top N set. The parameters are a range and a list of 12 values. Worksheet
    "Sheet <i>" has Region on rows, "Field Number <i>" on columns and Amount on
    colour. Sheet 0 filters Region to the 12 regions, Sheet 1 Amount to 0 to 100.

    Returns:
        ``path``.
    """
    path.write_text(_workbook(fields, calcs), encoding="utf-8")
    for i in range(sheets):
        params = CreateWorksheetInput.model_validate(
            {
                "filepath": str(path),
                "worksheet_name": f"Sheet {i}",
                "rows": ["Region"],
                "cols": [f"Field Number {i}"],
            }
        )
        reply = asyncio.run(tableau_create_worksheet(params))
        assert "Created worksheet" in reply, reply
        colour = AddEncodingInput.model_validate(
            {
                "filepath": str(path),
                "worksheet_name": f"Sheet {i}",
                "encoding_type": "color",
                "field_name": "Amount",
            }
        )
        reply = asyncio.run(tableau_add_encoding(colour))
        assert reply.startswith("Added color"), reply
    _add_filters(path, sheets)
    return path


def _add_filters(path: Path, sheets: int) -> None:
    """Filter Region to all members on Sheet 0 and Amount to a range on Sheet 1."""
    filters: list[dict[str, Any]] = [
        {
            "worksheet_name": "Sheet 0",
            "field_name": "Region",
            "values": [f"R{i}" for i in range(MEMBERS)],
        },
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "filter_type": "quantitative",
            "mode": "range",
            "min_value": "0",
            "max_value": "100",
        },
    ]
    for fields in filters[:sheets]:
        params = AddWorksheetFilterInput.model_validate(
            {"filepath": str(path), **fields}
        )
        reply = asyncio.run(tableau_add_worksheet_filter(params))
        assert reply.startswith("Added filter"), reply
