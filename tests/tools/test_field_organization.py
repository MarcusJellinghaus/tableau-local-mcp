"""Tests for the tools that add aliases, folders and table calculations."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import field_organization as fo
from tableau_local_mcp.workbook_io import _check_path

_SALES_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
{body}
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

_COLUMNS = """\
      <column caption='Amount' datatype='real' name='[Amount_1]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />"""

_WITH_SHEET_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Sales' name='federated.sales' />
          </datasources>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _sales(body: str = _COLUMNS) -> str:
    return _SALES_TWB.format(body=body)


def _ds(path: Path) -> etree._Element:
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource")
    )
    assert ds is not None
    return ds


def _region(
    datatype: str = "string", pairs: list[tuple[str, str]] | None = None
) -> str:
    """One Region column; ``pairs`` are (key, value) of its <aliases>, keys as written."""
    aliases = ""
    if pairs is not None:
        items = "".join(f"<alias key='{k}' value='{v}' />" for k, v in pairs)
        aliases = f"<aliases>{items}</aliases>"
    return (
        f"      <column caption='Region' datatype='{datatype}' name='[Region]' "
        f"role='dimension' type='nominal'>{aliases}</column>"
    )


def _aliases(path: Path, field: str = "Region") -> list[tuple[str, str]]:
    """The (key, value) pairs of the field's aliases, in document order."""
    col = _ds(path).find(f"column[@caption='{field}']")
    assert col is not None
    return [
        (a.get("key", ""), a.get("value", "")) for a in col.findall("aliases/alias")
    ]


def _add_alias(
    run_tool: Callable[..., str], path: Path, aliases: dict[str, str]
) -> str:
    return run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Region",
        aliases=aliases,
    )


def test_alias_second_call_keeps_the_first(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    _add_alias(run_tool, path, {"East": "E"})
    _add_alias(run_tool, path, {"West": "W"})

    assert _aliases(path) == [('"East"', "E"), ('"West"', "W")]


@pytest.mark.parametrize("new_value", ["Ost", "east"])
def test_alias_update_keeps_position_of_the_others(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], new_value: str
) -> None:
    pairs = [('"North"', "N"), ('"East"', "E"), ('"South"', "S")]
    path = write_twb(_sales(_region(pairs=pairs)))
    reply = _add_alias(run_tool, path, {"East": new_value})

    assert reply == "Updated aliases of 'Region'.", reply
    assert _aliases(path) == [('"North"', "N"), ('"East"', new_value), ('"South"', "S")]


def test_alias_duplicate_keys_collapse_to_one_at_first_position(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    pairs = [('"East"', "E1"), ('"West"', "W"), ('"East"', "E2")]
    path = write_twb(_sales(_region(pairs=pairs)))
    _add_alias(run_tool, path, {"East": "Ost"})

    assert _aliases(path) == [('"East"', "Ost"), ('"West"', "W")]


@pytest.mark.parametrize(
    ("datatype", "value", "key", "new_value", "new_key"),
    [
        ("string", "North", '"North"', "South", '"South"'),
        ("integer", "1", "1", "2", "2"),
        ("real", "1.5", "1.5", "2.5", "2.5"),
        ("boolean", "true", "true", "false", "false"),
        ("date", "2025-01-31", "#2025-01-31#", "2025-02-01", "#2025-02-01#"),
    ],
)
def test_alias_key_follows_datatype(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    datatype: str,
    value: str,
    key: str,
    new_value: str,
    new_key: str,
) -> None:
    path = write_twb(_sales(_region(datatype, [(key, "old")])))
    _add_alias(run_tool, path, {value: "X", new_value: "Y"})

    assert _aliases(path) == [(key, "X"), (new_key, "Y")]


def test_alias_wrongly_quoted_integer_key_is_rewritten(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_region("integer", [('"1"', "old")])))
    _add_alias(run_tool, path, {"1": "One"})

    assert _aliases(path) == [("1", "One")]


def test_alias_into_empty_aliases_element(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_region(pairs=[])))
    _add_alias(run_tool, path, {"East": "E"})

    col = _ds(path).find("column")
    assert col is not None
    assert len(col.findall("aliases")) == 1
    assert _aliases(path) == [('"East"', "E")]


@pytest.mark.parametrize(
    ("pairs", "aliases", "expected", "reply_text"),
    [
        pytest.param(
            [('"North"', "N"), ('"South"', "S")],
            {"South": "South"},
            [('"North"', "N")],
            "Updated aliases of 'Region'.",
            id="one-of-two",
        ),
        pytest.param(
            [('"North"', "N")],
            {"North": "North"},
            [],
            "Updated aliases of 'Region'.",
            id="last",
        ),
        pytest.param(
            [('"North"', "N")],
            {"West": "West"},
            [('"North"', "N")],
            "Updated aliases of 'Region'. No alias to remove: 'West'.",
            id="no-alias",
        ),
    ],
)
def test_alias_equal_to_value_removes_it(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    pairs: list[tuple[str, str]],
    aliases: dict[str, str],
    expected: list[tuple[str, str]],
    reply_text: str,
) -> None:
    path = write_twb(_sales(_region(pairs=pairs)))
    reply = _add_alias(run_tool, path, aliases)

    assert reply == reply_text, reply
    assert _aliases(path) == expected
    col = _ds(path).find("column")
    assert col is not None
    assert (col.find("aliases") is None) == (not expected)


def test_alias_lands_on_top_level_column_not_raw_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        "      <connection class='federated'>\n"
        "        <column name='Region' />\n"
        "      </connection>\n" + _COLUMNS
    )
    path = write_twb(_sales(body))
    run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Region",
        aliases={"East": "E"},
    )

    ds = _ds(path)
    raw = ds.find("connection/column")
    assert raw is not None
    assert raw.find("aliases") is None
    top = ds.find("column[@name='[Region]']")
    assert top is not None
    alias = top.find("aliases/alias")
    assert alias is not None
    assert alias.get("key") == '"East"'
    assert alias.get("value") == "E"


def test_alias_goes_before_desc_without_enabled(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        "      <column caption='Region' datatype='string' name='[Region]' "
        "role='dimension' type='nominal'>\n"
        "        <desc><formatted-text><run>Sales region</run></formatted-text></desc>\n"
        "      </column>"
    )
    path = write_twb(_sales(body))
    run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="region",
        aliases={"East": "E"},
    )

    col = _ds(path).find("column")
    assert col is not None
    assert [child.tag for child in col] == ["aliases", "desc"]
    aliases = col.find("aliases")
    assert aliases is not None
    assert aliases.get("enabled") is None


def test_folder_item_uses_column_name_for_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name="Money",
        field_names=["Amount"],
    )

    items = _ds(path).findall("folders-common/folder/folder-item")
    assert [item.get("name") for item in items] == ["[Amount_1]"]


def _folder_items(path: Path) -> dict[str, list[tuple[str, str]]]:
    """Each folder's name mapped to its (type, name) entries, in document order."""
    return {
        folder.get("name", ""): [
            (item.get("type", ""), item.get("name", ""))
            for item in folder.findall("folder-item")
        ]
        for folder in _ds(path).findall("folders-common/folder")
    }


def _organize(
    run_tool: Callable[..., str], path: Path, folder: str, fields: list[str]
) -> str:
    return run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name=folder,
        field_names=fields,
    )


def test_folder_second_call_reports_fields_that_left(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    _organize(run_tool, path, "F", ["Amount"])
    second = _organize(run_tool, path, "F", ["Region"])

    assert _folder_items(path) == {"F": [("field", "[Region]")]}
    assert second == "Set folder 'F'. No longer in this folder: Amount.", second


def test_folder_field_moves_out_of_its_old_folder(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    _organize(run_tool, path, "F", ["Amount"])
    reply = _organize(run_tool, path, "G", ["Amount"])

    assert _folder_items(path) == {"F": [], "G": [("field", "[Amount_1]")]}
    assert reply == "Set folder 'G'. Moved from folder 'F': Amount.", reply


def test_folder_keeps_its_hierarchies(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        _COLUMNS + "\n      <folders-common>\n        <folder name='F'>\n"
        "          <folder-item name='[Amount_1]' type='field' />\n"
        "          <folder-item name='[Hier]' type='drillpath' />\n"
        "        </folder>\n      </folders-common>"
    )
    path = write_twb(_sales(body))
    _organize(run_tool, path, "F", ["Region"])

    assert _folder_items(path) == {
        "F": [("drillpath", "[Hier]"), ("field", "[Region]")]
    }

    reply = _organize(run_tool, path, "F", [])

    assert reply == "Set folder 'F'. No longer in this folder: Region.", reply
    assert _folder_items(path) == {"F": [("drillpath", "[Hier]")]}


def test_folder_same_field_twice_gives_one_entry(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    _organize(run_tool, path, "F", ["Amount", "amount"])

    assert _folder_items(path) == {"F": [("field", "[Amount_1]")]}


_NO_TABLES_NOTE = "The field list is no longer grouped by table."


def test_folder_turns_off_grouping_by_table(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    layout = (
        "\n      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' "
        "show-structure='true' />"
    )
    path = write_twb(_sales(_COLUMNS + layout))
    reply = _organize(run_tool, path, "F", ["Amount"])

    assert reply == f"Set folder 'F'. {_NO_TABLES_NOTE}", reply
    layouts = _ds(path).findall("layout")
    assert len(layouts) == 1
    assert list(layouts[0].attrib.items()) == [
        ("dim-ordering", "alphabetic"),
        ("measure-ordering", "alphabetic"),
        ("show-structure", "false"),
    ]


def test_folder_creates_layout_at_its_schema_place(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = _COLUMNS + "\n      <semantic-values />"
    path = write_twb(_sales(body))
    reply = _organize(run_tool, path, "F", ["Amount"])

    assert reply == f"Set folder 'F'. {_NO_TABLES_NOTE}", reply
    ds = _ds(path)
    assert [child.tag for child in ds] == [
        "column",
        "column",
        "folders-common",
        "layout",
        "semantic-values",
    ]
    layout = ds.find("layout")
    assert layout is not None
    assert list(layout.attrib.items()) == [
        ("dim-ordering", "alphabetic"),
        ("measure-ordering", "alphabetic"),
        ("show-structure", "false"),
    ]


def test_folder_without_grouping_by_table_has_no_note(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    layout = "\n      <layout dim-ordering='alphabetic' show-structure='false' />"
    path = write_twb(_sales(_COLUMNS + layout))
    reply = _organize(run_tool, path, "F", ["Amount"])

    assert reply == "Set folder 'F'.", reply
    layout_elem = _ds(path).find("layout")
    assert layout_elem is not None
    assert layout_elem.get("show-structure") == "false"


def test_table_calc_lands_in_top_level_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_WITH_SHEET_TWB)
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        datasource_name="Sales",
    )

    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.findall("./datasources/datasource/column[@caption='Running']")
    assert root.findall(".//worksheet//column") == []


def test_table_calc_column_goes_before_layout(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_COLUMNS + "\n      <layout dim-ordering='alphabetic' />"))
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
    )

    tags = [child.tag for child in _ds(path)]
    assert tags == ["column", "column", "column", "layout"]


def test_table_calc_single_addressing_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        compute_using=["Region"],
    )

    calc = _ds(path).find("column[@caption='Running']/calculation")
    assert calc is not None
    tcs = calc.findall("table-calc")
    assert len(tcs) == 1
    assert tcs[0].get("ordering-type") == "Field"
    assert tcs[0].get("ordering-field") == "[federated.sales].[Region]"
    assert calc.find(".//table-calc-field") is None


def test_table_calc_several_addressing_fields(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        compute_using=["Region", "Amount"],
    )

    calc = _ds(path).find("column[@caption='Running']/calculation")
    assert calc is not None
    tc = calc.find("table-calc")
    assert tc is not None
    assert tc.get("ordering-type") == "Field"
    assert tc.get("ordering-field") is None
    assert [o.get("field") for o in tc.findall("order")] == [
        "[federated.sales].[Region]",
        "[federated.sales].[Amount_1]",
    ]
    assert calc.find(".//table-calc-field") is None
