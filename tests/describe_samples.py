"""Prepared workbooks of the describe tests, built in tmp_path through the server's tools.

Nothing here is committed: every workbook is a copy of the dummy-data sample.
"""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from llm_test_setups import SAMPLE, _edit
from lxml import etree

from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.annotations import (
    AddAnnotationInput,
    tableau_add_annotation,
)
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_tree import (
    ModifyDashboardLayoutInput,
    tableau_modify_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.field_organization import (
    AddAliasInput,
    OrganizeFoldersInput,
    tableau_add_alias,
    tableau_organize_folders,
)
from tableau_local_mcp.tools.field_properties import (
    SetFieldPropertiesInput,
    tableau_set_field_properties,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.tools.groups_bins import AddGroupInput, tableau_add_group
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook

RunTool = Callable[..., str]

# The nested layout of the prepared dashboard: two sheets side by side above a text,
# below the room left for the title zone
LAYOUT_TREE: dict[str, Any] = {
    "type": "vertical_container",
    "y": 10000,
    "h": 90000,
    "children": [
        {
            "type": "horizontal_container",
            "children": [
                {"type": "worksheet", "worksheet_name": "Regions"},
                {"type": "worksheet", "worksheet_name": "Products"},
            ],
        },
        {"type": "text", "text": "Preliminary numbers"},
    ],
}


def copy_sample(tmp_path: Path) -> Path:
    """Copy the sample .twbx into tmp_path as a 26.3 workbook.

    Returns:
        The path of the copy.
    """
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    _edit(path, ("version='18.1'", "version='26.3'"))
    return path


def _ok(reply: str, start: str) -> None:
    assert reply.startswith(start), reply


def build_dashboard_sample(tmp_path: Path, run_tool: RunTool) -> Path:
    """Build dashboard "Overview" with nested containers, a filter card and a filter action.

    Worksheets "Regions" (Region × Amount, bars, colour Product, filter Region) and
    "Products" (Product × Amount) sit side by side above a text zone, below the
    title "Sales 2025"; a filter card for Region of Regions is added, and a click on
    Regions filters Products.

    Returns:
        The path of the prepared workbook, in memory only.
    """
    path = copy_sample(tmp_path)
    filepath = str(path)
    _ok(
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=filepath,
            worksheet_name="Regions",
            rows=["Region"],
            cols=["Amount"],
            mark_type="Bar",
            color="Product",
        ),
        "Created worksheet",
    )
    _ok(
        run_tool(
            tableau_create_worksheet,
            CreateWorksheetInput,
            filepath=filepath,
            worksheet_name="Products",
            rows=["Product"],
            cols=["Amount"],
        ),
        "Created worksheet",
    )
    run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=filepath,
        worksheet_name="Regions",
        field_name="Region",
        mode="all",
    )
    _ok(
        run_tool(
            tableau_create_dashboard,
            CreateDashboardInput,
            filepath=filepath,
            dashboard_name="Overview",
            width=1000,
            height=800,
            title="Sales 2025",
            worksheets=[{"worksheet_name": "Regions"}, {"worksheet_name": "Products"}],
        ),
        "Created dashboard",
    )
    run_tool(
        tableau_modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        filepath=filepath,
        dashboard_name="Overview",
        layout=LAYOUT_TREE,
    )
    _ok(
        run_tool(
            tableau_add_dashboard_item,
            AddDashboardItemInput,
            filepath=filepath,
            dashboard_name="Overview",
            item_type="title",
            text="Sales 2025",
        ),
        "Added title item",
    )
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=filepath,
        dashboard_name="Overview",
        item_type="filter",
        worksheet_name="Regions",
        field_name="Region",
        x=80000,
        y=10000,
        w=20000,
        h=20000,
    )
    run_tool(
        tableau_add_action,
        AddActionInput,
        filepath=filepath,
        dashboard_name="Overview",
        action_name="Filter Products",
        action_type="filter",
        source_worksheets=["Regions"],
        target_worksheets=["Products"],
    )
    return path


# Variants of the XSD our tools never write: hidden='1', a description of several
# runs, an empty <aliases/>, a hierarchy in a folder as a drillpath item, and the
# value aliases of a parameter in both forms
_AMOUNT = (
    "<column datatype='real' hidden='1' name='[Amount]' role='measure'"
    " type='quantitative'><aliases />"
    "<desc><formatted-text><run>Amount in </run><run>EUR</run></formatted-text></desc>"
    "</column>"
)
_PLACES = (
    "<drill-paths><drill-path name='Places'><field>[Region]</field>"
    "<field>[Product]</field></drill-path></drill-paths>"
    "<folders-common><folder name='Geography'>"
    "<folder-item name='[Places]' type='drillpath' /></folder></folders-common>"
)
_PARAMETERS = (
    "<datasource hasconnection='false' inline='true' name='Parameters' version='26.3'>"
    "<column caption='Level' datatype='string' name='[Parameter 1]'"
    " param-domain-type='list' role='dimension' type='nominal' value='&quot;Low&quot;'>"
    "<calculation class='tableau' formula='&quot;Low&quot;' />"
    "<aliases><alias key='&quot;High&quot;' value='Hoch' /></aliases>"
    "<members><member alias='Niedrig' value='&quot;Low&quot;' />"
    "<member value='&quot;High&quot;' /></members></column></datasource>"
)


def build_field_parts_sample(tmp_path: Path, run_tool: RunTool) -> Path:
    """Build a workbook with a hidden field, descriptions, aliases, a folder and a group.

    Through the server's tools: Order Date hidden, as no sheet uses it; Region with a
    description, the aliases East → Eastern and West → Western, and in folder
    Geography with Order Date; group "Region Group" of Region with East+ (North,
    East) and Other (no values). By XML edits: Amount hidden='1' with a description of two runs and an
    empty <aliases/>; hierarchy Places (Region, Product) in folder Geography; list
    parameter Level with aliases of Low and High.

    Returns:
        The path of the prepared workbook, in memory only.
    """
    path = copy_sample(tmp_path)
    _edit(
        path,
        ("<aliases enabled='yes' />", f"<aliases enabled='yes' />{_AMOUNT}"),
        ("<extract count", f"{_PLACES}<extract count"),
        ("<datasources>", f"<datasources>{_PARAMETERS}"),
    )
    filepath = str(path)
    _ok(
        run_tool(
            tableau_set_field_properties,
            SetFieldPropertiesInput,
            filepath=filepath,
            field_name="Order Date",
            hidden=True,
        ),
        "Changed field 'Order Date': hidden",
    )
    _ok(
        run_tool(
            tableau_set_field_properties,
            SetFieldPropertiesInput,
            filepath=filepath,
            field_name="Region",
            description="Sales region of the order",
        ),
        "Changed field 'Region': description",
    )
    _ok(
        run_tool(
            tableau_add_alias,
            AddAliasInput,
            filepath=filepath,
            field_name="Region",
            aliases={"West": "Western", "East": "Eastern"},
        ),
        "Updated aliases",
    )
    organize_folder(run_tool, path, ["Region", "Order Date"])
    _ok(
        run_tool(
            tableau_add_group,
            AddGroupInput,
            filepath=filepath,
            group_name="Region Group",
            field_name="Region",
            groups={"Other": [], "East+": ["North", "East"]},
        ),
        "Added group",
    )
    return path


def organize_folder(run_tool: RunTool, path: Path, fields: list[str]) -> None:
    """Set the fields of folder Geography with tableau_organize_folders."""
    _ok(
        run_tool(
            tableau_organize_folders,
            OrganizeFoldersInput,
            filepath=str(path),
            folder_name="Geography",
            field_names=fields,
        ),
        "Set folder",
    )


SAMPLE_DS = "federated.07fu49913oy1311csguh715cu05l"

# Annotations our tools never write: point and mark annotations with coordinates
# (data values 4711.5 and Widget-9931), one of several runs with a field reference
# and a line break, one with a hyperlink run
_ANNOTATIONS = (
    "<annotation class='point' id='7'><formatted-text><run>Return wave</run>"
    "</formatted-text><point><visual-coordinate class='axis'>"
    "<coord axis-value='4711.5' cell-offset='0.5' /></visual-coordinate></point>"
    "<body x='-37' y='12' /></annotation>",
    "<annotation class='mark' id='8'><formatted-text><run>Top seller</run>"
    "</formatted-text><point><visual-coordinate class='mark'>"
    "<coord axis-value='&quot;Widget-9931&quot;' /></visual-coordinate></point>"
    "</annotation>",
    "<annotation class='area' id='9'><formatted-text><run bold='true'>Total</run>"
    f"<run> &lt;[{SAMPLE_DS}].[sum:Amount:qk]&gt;</run><run>Æ\nso far</run>"
    "</formatted-text><text x='0.2' y='0.8' /></annotation>",
    "<annotation class='area' id='10'><formatted-text>"
    "<run hyperlink='https://secret.example/report'>Open report</run>"
    "</formatted-text></annotation>",
)
# A story whose story point keeps an annotation of its own
_STORY = (
    "<dashboard name='Story' type='storyboard'><story-points>"
    "<story-point captured-sheet='Sheet 1' id='1'><currentDeltas>"
    "<worksheet name='Sheet 1'><annotations><annotation class='area' id='0'>"
    "<formatted-text><run>Story note</run></formatted-text></annotation>"
    "</annotations></worksheet></currentDeltas></story-point></story-points>"
    "</dashboard>"
)


def build_annotation_sample(tmp_path: Path, run_tool: RunTool) -> Path:
    """Build Sheet 1 with five annotations and a story point with one more.

    Through tableau_add_annotation: area "Peak in March" on the Product
    "Doohickey" (Sheet 1 has Product on Rows, Columns empty). Then, by XML edits in
    memory, after it: a point and a mark annotation with coordinates, an annotation
    of three runs ("Total <SUM(Amount)>", a line break, "so far"), one whose run has
    a hyperlink, and story "Story" whose story point holds the annotation
    "Story note".

    Returns:
        The path of the prepared workbook, in memory only.
    """
    path = copy_sample(tmp_path)
    _ok(
        run_tool(
            tableau_add_annotation,
            AddAnnotationInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            text="Peak in March",
            rows_position=["Doohickey"],
        ),
        "Added annotation",
    )
    tree = _parse_workbook_for_edit(str(path))
    root = tree.getroot()
    annotations = root.find("./worksheets/worksheet/table/annotations")
    assert annotations is not None
    for xml in _ANNOTATIONS:
        annotations.append(etree.fromstring(xml))
    dashboards = root.find("dashboards")
    if dashboards is None:
        worksheets = root.find("worksheets")
        assert worksheets is not None
        dashboards = etree.Element("dashboards")
        worksheets.addnext(dashboards)
    dashboards.append(etree.fromstring(_STORY))
    _store_workbook(str(path), tree)
    return path
