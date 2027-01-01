"""Tests for the details of a field named in list_fields.

Each detail is set with the tool a user calls, then read back with ``field_name``.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tableau_local_mcp import state
from tableau_local_mcp.reply_stop import LINE_CHARS
from tableau_local_mcp.tools import (
    calc_fields,
    field_organization,
    field_properties,
    groups_bins,
    sets,
    workbook,
)
from tableau_local_mcp.tools.sets import ListSetsInput
from tableau_local_mcp.workbook_io import _check_path

Run = Callable[..., str]

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
      <column caption='Ship Mode' datatype='string' name='[Ship Mode]' role='dimension' type='nominal' />
      <column caption='Ship Date' datatype='date' name='[Ship Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
</workbook>
"""

_REGION = "Region: internal [Region], dimension, string"


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    return write_twb(_TWB)


def _fields(run_tool: Run, path: Path, **fields: str) -> list[str]:
    reply = run_tool(
        workbook.list_fields,
        workbook.ListFieldsInput,
        file_path=str(path),
        **fields,
    )
    return reply.splitlines()


def _set(run_tool: Run, tool: Any, model: type, path: Path, **fields: Any) -> None:
    run_tool(tool, model, file_path=str(path), **fields)


def _describe(run_tool: Run, path: Path, field: str, text: str) -> None:
    _set(
        run_tool,
        field_properties.modify_field,
        field_properties.SetFieldPropertiesInput,
        path,
        field_name=field,
        description=text,
    )


def test_a_hidden_field_says_hidden(run_tool: Run, path: Path) -> None:
    _set(
        run_tool,
        field_properties.modify_field,
        field_properties.SetFieldPropertiesInput,
        path,
        field_name="Region",
        hidden=True,
    )

    assert _fields(run_tool, path, field_name="Region")[1:] == [_REGION, "hidden"]


def test_the_description_is_shown_in_quotes(run_tool: Run, path: Path) -> None:
    _describe(run_tool, path, "Region", "Sales region")

    assert _fields(run_tool, path, field_name="Region")[1:] == [
        _REGION,
        'description: "Sales region"',
    ]


def test_aliases_are_shown_value_to_alias(run_tool: Run, path: Path) -> None:
    _set(
        run_tool,
        field_organization.add_alias,
        field_organization.AddAliasInput,
        path,
        field_name="Region",
        aliases={"West": "Westen", "East": "Ost"},
    )

    assert _fields(run_tool, path, field_name="Region")[1:] == [
        _REGION,
        "aliases (2): East → Ost, West → Westen",
    ]


def test_the_folder_is_named(run_tool: Run, path: Path) -> None:
    _set(
        run_tool,
        field_organization.modify_folder,
        field_organization.OrganizeFoldersInput,
        path,
        folder_name="Geography",
        field_names=["Region"],
    )

    assert _fields(run_tool, path, field_name="Region")[1:] == [
        _REGION,
        "folder: Geography",
    ]


def test_a_group_names_its_field_and_members(run_tool: Run, path: Path) -> None:
    _set(
        run_tool,
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        path,
        group_name="Region Groups",
        field_name="Region",
        groups={"East+West": ["West", "East"], "North": ["North"]},
    )

    lines = _fields(run_tool, path, field_name="Region Groups")

    assert lines[2:] == [
        "group of Region",
        "group East+West (2): East, West",
        "group North (1): North",
    ], lines


def test_a_group_with_other_says_what_it_holds(run_tool: Run, path: Path) -> None:
    _set(
        run_tool,
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        path,
        group_name="Region Groups",
        field_name="Region",
        groups={"North": ["North"]},
    )
    calc = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find(".//column[@name='[Region Groups]']/calculation")
    )
    assert calc is not None
    calc.set("default", '"Other"')

    lines = _fields(run_tool, path, field_name="Region Groups")

    assert lines[-2:] == ["group North (1): North", "group Other: all other values"]


@pytest.mark.parametrize(
    ("compute_using", "shown"),
    [
        (["Region"], "compute using: Region"),
        (["Category", "Region"], "compute using: Category, Region"),
    ],
)
def test_compute_using_names_the_addressing_fields(
    run_tool: Run, path: Path, compute_using: list[str], shown: str
) -> None:
    _set(
        run_tool,
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        path,
        field_name="Running Amount",
        formula="RUNNING_SUM(SUM([Amount]))",
        compute_using=compute_using,
    )

    lines = _fields(run_tool, path, field_name="Running")

    assert lines[-1] == shown, lines
    assert lines[2].startswith("formula: "), lines


def test_every_match_gets_its_details_below_its_own_line(
    run_tool: Run, path: Path
) -> None:
    _describe(run_tool, path, "Ship Mode", "How it ships")
    _describe(run_tool, path, "Ship Date", "When it ships")

    assert _fields(run_tool, path, field_name="Ship") == [
        "Sales: 2 of 5 fields match 'Ship'",
        "Ship Mode: internal [Ship Mode], dimension, string",
        'description: "How it ships"',
        "Ship Date: internal [Ship Date], dimension, date",
        'description: "When it ships"',
    ]


def test_a_field_without_details_keeps_its_short_reply(
    run_tool: Run, path: Path
) -> None:
    assert _fields(run_tool, path, field_name="Category") == [
        "Sales: 1 of 5 fields match 'Category'",
        "Category: internal [Category], dimension, string",
    ]


def test_the_overview_shows_no_details(run_tool: Run, path: Path) -> None:
    before = _fields(run_tool, path)
    _describe(run_tool, path, "Region", "Sales region")

    assert _fields(run_tool, path) == before


def test_a_long_alias_list_wraps(run_tool: Run, path: Path) -> None:
    aliases = {f"Value {n:03}": f"Alias number {n:03}" for n in range(300)}
    _set(
        run_tool,
        field_organization.add_alias,
        field_organization.AddAliasInput,
        path,
        field_name="Region",
        aliases=aliases,
    )

    lines = _fields(run_tool, path, field_name="Region")

    assert lines[2].startswith("aliases (300): Value 000 → Alias number 000, "), lines
    assert len(lines) > 4, lines
    assert all(len(line) <= LINE_CHARS for line in lines), lines
    assert lines[-1].endswith("Value 299 → Alias number 299"), lines


def _add_set(run_tool: Run, path: Path, **fields: Any) -> None:
    _set(run_tool, sets.add_set, sets.AddSetInput, path, **fields)


def _sets(run_tool: Run, path: Path, **fields: str) -> list[str]:
    reply = run_tool(sets.list_sets, ListSetsInput, file_path=str(path), **fields)
    return reply.splitlines()


def test_a_manual_set_names_its_field(run_tool: Run, path: Path) -> None:
    _add_set(
        run_tool,
        path,
        set_name="Region Set",
        field_name="Region",
        members=["East", "West"],
    )

    assert _sets(run_tool, path, set_name="Region Set")[1:] == [
        "Region Set: manual, 2 members",
        "field: [Region]",
        "members (2): East, West",
    ]


def test_a_top_n_set_gets_no_field_line(run_tool: Run, path: Path) -> None:
    _add_set(
        run_tool,
        path,
        set_name="Top Regions",
        field_name="Region",
        top_n=3,
        top_by_field="Amount",
    )

    lines = _sets(run_tool, path, set_name="Top Regions")

    assert len(lines) == 2, lines
    assert not any(line.startswith("field: ") for line in lines), lines


def test_the_set_overview_names_no_field_of_a_manual_set(
    run_tool: Run, path: Path
) -> None:
    _add_set(
        run_tool,
        path,
        set_name="Region Set",
        field_name="Region",
        members=["East", "West"],
    )

    assert _sets(run_tool, path) == [
        "Sales: 1 sets",
        "Region Set: manual, 2 members",
    ]


_HIERARCHY = """<drill-paths>
        <drill-path name='Geo'><field>[Region]</field><field>[Category]</field></drill-path>
        <drill-path name='Shipping'><field>[Ship Mode]</field></drill-path>
      </drill-paths>
      <folders-common>
        <folder name='Places'><folder-item name='[Region]' type='field' /></folder>
        <folder name='Paths'><folder-item name='[Category]' type='drillpath' /></folder>
      </folders-common>
    </datasource>"""


def test_the_hierarchy_of_a_field_is_named_after_its_folder(
    run_tool: Run, write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(_TWB.replace("</datasource>", _HIERARCHY))

    assert _fields(run_tool, path, field_name="Region")[1:] == [
        _REGION,
        "folder: Places",
        "hierarchy: Geo (Region > Category)",
    ]
    # The folder entry of a hierarchy is not the folder of a field of that name
    assert _fields(run_tool, path, field_name="Category")[1:] == [
        "Category: internal [Category], dimension, string",
        "hierarchy: Geo (Region > Category)",
    ]


def test_the_overview_lists_the_hierarchies(
    run_tool: Run, write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(_TWB.replace("</datasource>", _HIERARCHY))

    assert _fields(run_tool, path)[1] == (
        "hierarchies (2): Geo (Region > Category), Shipping (Ship Mode)"
    )
