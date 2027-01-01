"""Tests for modify_hierarchy and for what other tools do with a field in a hierarchy."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools import (
    calc_fields,
    field_organization,
    field_properties,
    groups_bins,
    sets,
)
from tableau_local_mcp.workbook_io import _check_path

Run = Callable[..., str]

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='5'>
        <calculation class='tableau' formula='5' />
      </column>
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Product' datatype='string' name='[Product]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
      <column caption='Ship Date' datatype='date' name='[Ship Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
</workbook>
"""


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(_TWB)


def _ds(path: Path) -> etree._Element:
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource[@name='federated.sales']")
    )
    assert ds is not None
    return ds


def _hierarchy(
    run_tool: Run, path: Path, name: str, fields: list[str], **more: Any
) -> str:
    return run_tool(
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        file_path=str(path),
        hierarchy_name=name,
        field_names=fields,
        **more,
    )


def _folder(run_tool: Run, path: Path, name: str, fields: list[str]) -> str:
    return run_tool(
        field_organization.modify_folder,
        field_organization.OrganizeFoldersInput,
        file_path=str(path),
        folder_name=name,
        field_names=fields,
    )


def _modify_field(run_tool: Run, path: Path, field: str, **changes: Any) -> str:
    return run_tool(
        field_properties.modify_field,
        field_properties.SetFieldPropertiesInput,
        file_path=str(path),
        field_name=field,
        **changes,
    )


def _remove_field(run_tool: Run, path: Path, field: str) -> str:
    return run_tool(
        calc_fields.remove_calculated_field,
        calc_fields.RemoveCalculatedFieldInput,
        file_path=str(path),
        field_name=field,
    )


def _calc(run_tool: Run, path: Path, name: str, formula: str, **more: Any) -> None:
    run_tool(
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        file_path=str(path),
        field_name=name,
        formula=formula,
        **more,
    )


def _paths(path: Path) -> dict[str, list[str]]:
    return {
        p.get("name", ""): [f.text or "" for f in p.findall("field")]
        for p in _ds(path).findall("drill-paths/drill-path")
    }


def _items(path: Path) -> list[tuple[str, str, str]]:
    """(folder, item name, item type) of every folder item."""
    return [
        (folder.get("name", ""), item.get("name", ""), item.get("type", ""))
        for folder in _ds(path).findall("folders-common/folder")
        for item in folder.findall("folder-item")
    ]


def _put_in_folder(path: Path, folder: str, name: str, item_type: str) -> None:
    """Add a folder item as Tableau writes it; no tool puts a hierarchy in a folder."""
    ds = _ds(path)
    common = ds.find("folders-common")
    if common is None:
        common = etree.SubElement(ds, "folders-common")
    elem = etree.SubElement(common, "folder", name=folder)
    etree.SubElement(elem, "folder-item", name=name, type=item_type)


def test_create_reorder_and_remove(run_tool: Run, path: Path) -> None:
    assert _hierarchy(run_tool, path, "Geo", ["Region", "Product"]) == (
        "Set hierarchy 'Geo'."
    )
    assert _paths(path) == {"Geo": ["[Region]", "[Product]"]}

    assert _hierarchy(run_tool, path, "geo", ["Product", "Region"]) == (
        "Set hierarchy 'Geo'."
    )
    assert _paths(path) == {"Geo": ["[Product]", "[Region]"]}

    assert _hierarchy(run_tool, path, "GEO", []) == "Removed hierarchy 'Geo'."
    assert _ds(path).find("drill-paths") is None


def test_an_exact_name_wins_over_another_case(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Geo", ["Region"])
    ds_paths = _ds(path).find("drill-paths")
    assert ds_paths is not None
    etree.SubElement(ds_paths, "drill-path", name="geo")

    _hierarchy(run_tool, path, "geo", ["Product"])

    assert _paths(path) == {"Geo": ["[Region]"], "geo": ["[Product]"]}


def test_what_tableau_wrote_and_the_folder_entry_stay(
    run_tool: Run, path: Path
) -> None:
    _hierarchy(run_tool, path, "Geo", ["Region"])
    drill_path = _ds(path).find("drill-paths/drill-path")
    assert drill_path is not None
    drill_path.set("server-id", "7")
    drill_path.set("layered", "true")
    etree.SubElement(drill_path, "desc")
    _put_in_folder(path, "Places", "[Geo]", "drillpath")

    _hierarchy(run_tool, path, "geo", ["Product", "Region"])

    drill_path = _ds(path).find("drill-paths/drill-path")
    assert drill_path is not None
    assert sorted(drill_path.attrib.items()) == [
        ("layered", "true"),
        ("name", "Geo"),
        ("server-id", "7"),
    ]
    assert [child.tag for child in drill_path] == ["field", "field", "desc"]
    assert _items(path) == [("Places", "[Geo]", "drillpath")]

    _hierarchy(run_tool, path, "Geo", [])

    assert _items(path) == []


def test_dates_calculations_groups_and_bins_are_accepted(
    run_tool: Run, path: Path
) -> None:
    _calc(run_tool, path, "Label", "[Region] + [Product]", data_type="string")
    run_tool(
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        file_path=str(path),
        group_name="Areas",
        field_name="Region",
        groups={"North": ["North"]},
    )
    run_tool(
        groups_bins.add_bin,
        groups_bins.AddBinInput,
        file_path=str(path),
        field_name="Amount",
        bin_size=100,
        bin_name="Steps",
    )

    _hierarchy(run_tool, path, "All", ["Ship Date", "Label", "Areas", "Steps"])

    assert len(_paths(path)["All"]) == 4


def test_names_ignore_case_and_are_taken_once(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Geo", ["region", "PRODUCT", "Region"])

    assert _paths(path) == {"Geo": ["[Region]", "[Product]"]}


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("Region Set", "is a set"),
        ("Threshold", "is a parameter"),
        ("Nope", "not found"),
        ("Amount", "is a measure"),
        ("Total", "is a measure"),
    ],
)
def test_refused_fields(run_tool: Run, path: Path, field: str, message: str) -> None:
    run_tool(
        sets.add_set,
        sets.AddSetInput,
        file_path=str(path),
        set_name="Region Set",
        field_name="Region",
        members=["East"],
    )
    _calc(run_tool, path, "Total", "SUM([Amount])")

    with pytest.raises(ToolFailure, match=f"'{field}'.*{message}"):
        _hierarchy(run_tool, path, "Geo", ["Region", field])

    assert _paths(path) == {}


@pytest.mark.parametrize(
    ("existing", "message"),
    [
        ([], "The datasource has no hierarchy"),
        (["Geo", "Items"], "Hierarchies: Geo, Items"),
    ],
)
def test_removing_an_unknown_hierarchy_is_refused(
    run_tool: Run, path: Path, existing: list[str], message: str
) -> None:
    for name, field in zip(existing, ["Region", "Product"], strict=False):
        _hierarchy(run_tool, path, name, [field])

    with pytest.raises(ToolFailure, match=message):
        _hierarchy(run_tool, path, "Nope", [])


def test_a_field_leaves_its_folder(run_tool: Run, path: Path) -> None:
    _folder(run_tool, path, "Places", ["Region", "Product", "Category"])

    assert _hierarchy(run_tool, path, "Geo", ["Region", "Product"]) == (
        "Set hierarchy 'Geo'. Moved from folder 'Places': Region, Product."
    )
    assert _items(path) == [("Places", "[Category]", "field")]


def test_a_field_leaves_its_old_hierarchy(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Items", ["Category", "Product"])

    assert _hierarchy(run_tool, path, "Geo", ["Region", "Product"]) == (
        "Set hierarchy 'Geo'. Moved from hierarchy 'Items': Product."
    )
    assert _paths(path) == {
        "Items": ["[Category]"],
        "Geo": ["[Region]", "[Product]"],
    }


def test_a_hierarchy_that_loses_its_last_field_goes(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Items", ["Product"])
    _put_in_folder(path, "Things", "[Items]", "drillpath")

    assert _hierarchy(run_tool, path, "Geo", ["Region", "Product"]) == (
        "Set hierarchy 'Geo'. Moved from hierarchy 'Items': Product."
        " Removed hierarchy 'Items': it has no field left."
    )
    assert _paths(path) == {"Geo": ["[Region]", "[Product]"]}
    assert _items(path) == []


def test_modify_folder_refuses_a_field_in_a_hierarchy(
    run_tool: Run, path: Path
) -> None:
    _hierarchy(run_tool, path, "Geo", ["Region"])

    with pytest.raises(ToolFailure, match="'Region'.*'Geo'.*modify_hierarchy"):
        _folder(run_tool, path, "Places", ["Category", "Region"])

    assert _ds(path).find("folders-common") is None


def test_a_field_in_a_hierarchy_stays_a_dimension(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Geo", ["Region"])

    with pytest.raises(ToolFailure, match="'Region'.*'Geo'.*modify_hierarchy"):
        _modify_field(run_tool, path, "Region", role="measure")

    assert _ds(path).find("column[@name='[Region]'][@role='dimension']") is not None
    _modify_field(run_tool, path, "Region", role="dimension")


def test_a_renamed_field_stays_in_its_hierarchy(run_tool: Run, path: Path) -> None:
    _hierarchy(run_tool, path, "Geo", ["Region", "Product"])

    _modify_field(run_tool, path, "Region", new_name="Area")

    assert _paths(path) == {"Geo": ["[Region]", "[Product]"]}


def test_removing_fields_of_a_hierarchy(run_tool: Run, path: Path) -> None:
    _calc(run_tool, path, "A", "'a'", data_type="string")
    _calc(run_tool, path, "B", "'b'", data_type="string")
    _hierarchy(run_tool, path, "Letters", ["A", "B"])
    _put_in_folder(path, "Things", "[Letters]", "drillpath")

    first = _remove_field(run_tool, path, "A")

    assert first.endswith("Also removed from hierarchy 'Letters'."), first
    assert len(_paths(path)["Letters"]) == 1

    last = _remove_field(run_tool, path, "B")

    assert last.endswith(
        "Also removed from hierarchy 'Letters'."
        " Hierarchy 'Letters' had no other field and was removed."
    ), last
    assert _ds(path).find("drill-paths") is None
    assert _items(path) == []


def test_a_field_and_a_hierarchy_of_one_name(run_tool: Run, path: Path) -> None:
    _calc(run_tool, path, "Geo", "'g'", data_type="string")
    stored = _ds(path).find("column[@caption='Geo']")
    assert stored is not None
    # Tableau gives a field from the data the name its hierarchy may have too
    stored.set("name", "[Geo]")
    _hierarchy(run_tool, path, "Geo", ["Region"])
    _put_in_folder(path, "Paths", "[Geo]", "drillpath")

    reply = _remove_field(run_tool, path, "Geo")

    assert "Also removed" not in reply, reply
    assert _paths(path) == {"Geo": ["[Region]"]}
    assert _items(path) == [("Paths", "[Geo]", "drillpath")]
