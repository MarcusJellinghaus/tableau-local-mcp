"""Tests for the tools that add aliases, folders and table calculations."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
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

_TWO_DS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='First' name='federated.first'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
    <datasource caption='Second' name='federated.second'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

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
    first = _add_alias(run_tool, path, {"East": "E"})
    second = _add_alias(run_tool, path, {"West": "W"})

    assert first.startswith("Successfully updated aliases"), first
    assert "**Set:** 'West' → 'W'" in second, second
    assert _aliases(path) == [('"East"', "E"), ('"West"', "W")]


@pytest.mark.parametrize("new_value", ["Ost", "east"])
def test_alias_update_keeps_position_of_the_others(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], new_value: str
) -> None:
    pairs = [('"North"', "N"), ('"East"', "E"), ('"South"', "S")]
    path = write_twb(_sales(_region(pairs=pairs)))
    reply = _add_alias(run_tool, path, {"East": new_value})

    assert reply.startswith("Successfully"), reply
    assert "Removed" not in reply
    assert _aliases(path) == [('"North"', "N"), ('"East"', new_value), ('"South"', "S")]


def test_alias_duplicate_keys_collapse_to_one_at_first_position(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    pairs = [('"East"', "E1"), ('"West"', "W"), ('"East"', "E2")]
    path = write_twb(_sales(_region(pairs=pairs)))
    reply = _add_alias(run_tool, path, {"East": "Ost"})

    assert reply.startswith("Successfully"), reply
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
    reply = _add_alias(run_tool, path, {value: "X", new_value: "Y"})

    assert reply.startswith("Successfully"), reply
    assert _aliases(path) == [(key, "X"), (new_key, "Y")]


def test_alias_wrongly_quoted_integer_key_is_rewritten(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_region("integer", [('"1"', "old")])))
    reply = _add_alias(run_tool, path, {"1": "One"})

    assert reply.startswith("Successfully"), reply
    assert _aliases(path) == [("1", "One")]


def test_alias_into_empty_aliases_element(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_region(pairs=[])))
    reply = _add_alias(run_tool, path, {"East": "E"})

    assert reply.startswith("Successfully"), reply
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
            "**Removed:** 'South'",
            id="one-of-two",
        ),
        pytest.param(
            [('"North"', "N")],
            {"North": "North"},
            [],
            "**Removed:** 'North'",
            id="last",
        ),
        pytest.param(
            [('"North"', "N")],
            {"West": "West"},
            [('"North"', "N")],
            "**No alias to remove:** 'West'",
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

    assert reply.startswith("Successfully"), reply
    assert reply_text in reply, reply
    assert _aliases(path) == expected
    col = _ds(path).find("column")
    assert col is not None
    assert (col.find("aliases") is None) == (not expected)


def test_alias_empty_mapping_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_region(pairs=[('"North"', "N")])))
    reply = _add_alias(run_tool, path, {})

    assert reply.startswith("Error: No aliases given"), reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert _aliases(path) == [('"North"', "N")]


def test_alias_unknown_field_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Nope",
        aliases={"a": "b"},
    )

    assert reply.startswith("Error: Field 'Nope' not found"), reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert len(_ds(path).findall("column")) == 2


def test_alias_lands_on_top_level_column_not_raw_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        "      <connection class='federated'>\n"
        "        <column name='Region' />\n"
        "      </connection>\n" + _COLUMNS
    )
    path = write_twb(_sales(body))
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Region",
        aliases={"East": "E"},
    )

    assert not reply.startswith("Error"), reply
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
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="region",
        aliases={"East": "E"},
    )

    assert not reply.startswith("Error"), reply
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
    reply = run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name="Money",
        field_names=["Amount"],
    )

    assert not reply.startswith("Error"), reply
    assert "Role" not in reply
    items = _ds(path).findall("folders-common/folder/folder-item")
    assert [item.get("name") for item in items] == ["[Amount_1]"]


def test_folder_unknown_field_is_an_error_and_creates_nothing(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name="Money",
        field_names=["Amount", "Nope", "Gone"],
    )

    assert reply.startswith("Error: Field(s) not found"), reply
    assert "Nope, Gone" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert _ds(path).find("folders-common") is None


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
    first = _organize(run_tool, path, "F", ["Amount"])
    second = _organize(run_tool, path, "F", ["Region"])

    assert first.startswith("Successfully organized folder"), first
    assert second.startswith("Successfully organized folder"), second
    assert _folder_items(path) == {"F": [("field", "[Region]")]}
    assert "**No longer in this folder:** Amount" in second, second
    assert "**Fields (1):** Region" in second, second


def test_folder_field_moves_out_of_its_old_folder(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    _organize(run_tool, path, "F", ["Amount"])
    reply = _organize(run_tool, path, "G", ["Amount"])

    assert reply.startswith("Successfully organized folder"), reply
    assert _folder_items(path) == {"F": [], "G": [("field", "[Amount_1]")]}
    assert "**Moved from folder 'F':** Amount" in reply, reply
    assert "No longer in this folder" not in reply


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
    reply = _organize(run_tool, path, "F", ["Region"])

    assert reply.startswith("Successfully organized folder"), reply
    assert _folder_items(path) == {
        "F": [("drillpath", "[Hier]"), ("field", "[Region]")]
    }

    reply = _organize(run_tool, path, "F", [])

    assert reply.startswith("Successfully organized folder"), reply
    assert "**Fields (0):** none" in reply, reply
    assert "**No longer in this folder:** Region" in reply, reply
    assert _folder_items(path) == {"F": [("drillpath", "[Hier]")]}


def test_folder_same_field_twice_gives_one_entry(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = _organize(run_tool, path, "F", ["Amount", "amount"])

    assert reply.startswith("Successfully organized folder"), reply
    assert "**Fields (1):** Amount" in reply, reply
    assert _folder_items(path) == {"F": [("field", "[Amount_1]")]}


def test_table_calc_several_datasources_without_name_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
    )

    assert reply.startswith("Error"), reply
    assert "First" in reply
    assert "Second" in reply


def test_table_calc_lands_in_top_level_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_WITH_SHEET_TWB)
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        datasource_name="Sales",
    )

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.findall("./datasources/datasource/column[@caption='Running']")
    assert root.findall(".//worksheet//column") == []


def test_table_calc_column_goes_before_layout(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_COLUMNS + "\n      <layout dim-ordering='alphabetic' />"))
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
    )

    assert not reply.startswith("Error"), reply
    tags = [child.tag for child in _ds(path)]
    assert tags == ["column", "column", "column", "layout"]


def test_table_calc_single_addressing_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region",
    )

    assert not reply.startswith("Error"), reply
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
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region, Amount",
    )

    assert not reply.startswith("Error"), reply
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


def test_table_calc_unknown_addressing_field_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region,Nope",
    )

    assert reply.startswith("Error: Field(s) not found"), reply
    assert "Nope" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert _ds(path).find("column[@caption='Running']") is None
