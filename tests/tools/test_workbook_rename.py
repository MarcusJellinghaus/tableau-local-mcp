"""Tests for renaming a data source caption in tools/workbook.py."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools import workbook as wb
from tableau_local_mcp.workbook_io import _parse_workbook

_RENAME_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='demo' name='federated.demo'>
      <connection class='federated'><named-connections>
        <named-connection caption='demo' name='textscan.demo'>
          <connection class='textscan' filename='demo.csv' />
        </named-connection>
      </named-connections></connection>
    </datasource>
    <datasource caption='Costs' name='federated.costs'>
      <connection class='textscan' filename='costs.csv' />
    </datasource>
  </datasources>
  <shared-views>
    <shared-view name='federated.demo'>
      <datasources><datasource name='federated.demo' /></datasources>
    </shared-view>
  </shared-views>
  <actions>
    <datasources><datasource caption='demo' name='federated.demo' /></datasources>
  </actions>
  <worksheets>
    <worksheet name='Sheet 1'><table><view><datasources>
      <datasource caption='demo' name='federated.demo' />
      <datasource caption='Costs' name='federated.costs' />
    </datasources></view></table></worksheet>
    <worksheet name='Sheet 2'><table><view><datasources>
      <datasource caption='Old' name='federated.demo' />
    </datasources></view></table></worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'><datasources>
      <datasource caption='demo' name='federated.demo' />
    </datasources></dashboard>
  </dashboards>
</workbook>
"""


def _captions(path: Path, name: str) -> list[str | None]:
    root = _parse_workbook(str(path)).getroot()
    return [
        ds.get("caption")
        for ds in root.iterfind(".//datasources/datasource")
        if ds.get("name") == name
    ]


def _rename(
    run_tool: Callable[..., str], path: Path, datasource_name: str, new_caption: str
) -> str:
    return run_tool(
        wb.tableau_set_datasource_caption,
        wb.SetDatasourceCaptionInput,
        filepath=str(path),
        datasource_name=datasource_name,
        new_caption=new_caption,
    )


def test_rename_updates_all_references_and_old_name_is_gone(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Sales")
    assert "\n" not in reply.strip(), reply
    assert "'demo'" in reply and "'Sales'" in reply, reply
    assert "5 references" in reply, reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6

    with pytest.raises(ToolFailure, match="not found") as info:
        _rename(run_tool, path, "demo", "Again")
    assert "Sales" in str(info.value)
    assert _captions(path, "federated.demo") == ["Sales"] * 6

    with pytest.raises(ToolFailure, match="empty"):
        _rename(run_tool, path, "Sales", "")
    assert _captions(path, "federated.demo") == ["Sales"] * 6


def test_rename_leaves_other_datasource_untouched(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Sales")

    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.costs") == ["Costs", "Costs"]


def test_rename_keeps_named_connection_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Sales")

    assert reply.startswith("Renamed datasource"), reply
    named = _parse_workbook(str(path)).getroot().find(".//named-connection")
    assert named is not None
    assert named.get("caption") == "demo"


@pytest.mark.parametrize(
    ("datasource_name", "new_caption", "expected"),
    [
        ("Nope", "Sales", "not found"),
        ("demo", "", "empty"),
        ("demo", "   ", "empty"),
        ("demo", "Parameters", "reserved"),
        ("demo", "parameters", "reserved"),
        ("demo", "costs", "already uses"),
        ("demo", "FEDERATED.COSTS", "already uses"),
    ],
)
def test_rename_refusal_leaves_cache_unchanged(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    datasource_name: str,
    new_caption: str,
    expected: str,
) -> None:
    path = write_twb(_RENAME_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match=expected):
        _rename(run_tool, path, datasource_name, new_caption)

    assert etree.tostring(_parse_workbook(str(path))) == before


def test_rename_refuses_ambiguous_caption_but_accepts_internal_name(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _RENAME_TWB.replace(
        "caption='Costs' name='federated.costs'>",
        "caption='demo' name='federated.costs'>",
        1,
    )
    assert twb != _RENAME_TWB
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match="Multiple datasources"):
        _rename(run_tool, path, "demo", "Sales")
    assert etree.tostring(_parse_workbook(str(path))) == before

    reply = _rename(run_tool, path, "federated.costs", "Costs 2")
    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.costs") == ["Costs 2", "Costs 2"]


def test_rename_to_same_name_repairs_stale_references(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "demo")

    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.demo") == ["demo"] * 6


def test_rename_changes_case(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Demo")

    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.demo") == ["Demo"] * 6


def test_rename_strips_new_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "  Sales  ")

    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6


def test_rename_with_uncaptioned_other_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    parameters = (
        "<datasource hasconnection='false' inline='true' name='Parameters' "
        "version='18.1' />"
    )
    twb = _RENAME_TWB.replace(
        "<datasources>\n", f"<datasources>\n    {parameters}\n", 1
    )
    assert parameters in twb
    path = write_twb(twb)

    reply = _rename(run_tool, path, "demo", "Sales")

    assert reply.startswith("Renamed datasource"), reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6
