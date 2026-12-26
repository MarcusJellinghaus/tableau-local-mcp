"""Set XML for the tableau_modify_set tests, and helpers that call the tool on it."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools import sets
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

USER = "{http://www.tableausoftware.com/xml/user}"
SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
)
_SALES_END = "    </datasource>\n  </datasources>"


def with_sales(*xml: str, twb: str = BASE_TWB) -> str:
    """Return the workbook text with ``xml`` appended to the Sales datasource."""
    assert twb.count(_SALES_END) == 1
    body = "".join(f"      {x}\n" for x in xml)
    return twb.replace(_SALES_END, f"{body}{_SALES_END}")


def set_group(caption: str, body: str) -> str:
    """Return a set group with the given groupfilters."""
    return (
        f"<group caption='{caption}' name='[{caption}]' name-style='unqualified' "
        f"user:ui-builder='filter-group'>{body}</group>"
    )


def member_filter(key: str, level: str = "[Region]") -> str:
    """Return a member groupfilter with the raw key given."""
    return f"<groupfilter function='member' level='{level}' member='{key}' />"


def union_filter(*members: str, level: str = "[Region]") -> str:
    """Return a union of member groupfilters with the raw keys given."""
    kids = "".join(member_filter(m, level) for m in members)
    return f"<groupfilter function='union' user:ui-marker='filter-group'>{kids}</groupfilter>"


EAST = member_filter('"East"')
EAST_WEST = set_group("S", union_filter('"East"', '"West"'))
RANGE = "<groupfilter from='\"A\"' function='range' level='[Region]' to='\"C\"' />"
MIXED = f"<groupfilter function='union'>{EAST}{RANGE}</groupfilter>"
# Store is an integer dimension of Sales.
STORE = (
    "<column caption='Store' datatype='integer' name='[Store]' role='dimension' "
    "type='ordinal' />"
)


def top_set(
    end: str = "top", order: str = "SUM([Amount])", units: str = "records"
) -> str:
    """Return a Top N set 'Top' on Region with five records; no order for ``order=""``."""
    order_gf = (
        f"<groupfilter direction='DESC' expression='{order}' function='order'>"
        "<groupfilter function='level-members' level='[Region]' /></groupfilter>"
        if order
        else "<groupfilter function='level-members' level='[Region]' />"
    )
    return set_group(
        "Top",
        f"<groupfilter count='5' end='{end}' function='end' units='{units}'>"
        f"{order_gf}</groupfilter>",
    )


TOP = top_set()


def cached(path: Path) -> etree._ElementTree:
    """Return the cached tree of the workbook at ``path``."""
    return state.context.workbooks[_check_path(str(path))]


def cached_group(path: Path, caption: str) -> etree._Element:
    """Return the cached set group with the caption given."""
    found = cached(path).getroot().find(f".//group[@caption='{caption}']")
    assert found is not None
    return found


def modify(run_tool: RunTool, path: Path, **args: Any) -> str:
    """Call tableau_modify_set on the Sales datasource; set_name defaults to "S"."""
    return run_tool(
        sets.tableau_modify_set,
        sets.ModifySetInput,
        filepath=str(path),
        datasource_name="Sales",
        **{"set_name": "S", **args},
    )
