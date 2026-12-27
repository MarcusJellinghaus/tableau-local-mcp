"""tableau_modify_calculated_field writes the new formula and datatype into the field's copies."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from llm_test_setups import SAMPLE
from lxml import etree

from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import workbook
from tableau_local_mcp.workbook_io import _parse_workbook

Run = Callable[..., str]

_NET = (
    "<column caption='Net Amount' datatype='real' name='[Calculation_1]' "
    "role='measure' type='quantitative'>"
    "<calculation class='tableau' formula='{formula}' /></column>"
)
_BARE = (
    "<column caption='Net Amount' datatype='real' name='[Calculation_1]' "
    "role='measure' type='quantitative' />"
)
_AMOUNT = (
    "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
    "type='quantitative' />"
)
_OLD = "[Amount] / 1.19"
_NEW = "[Amount] / 1.07"


def _deps(datasource: str, *columns: str) -> str:
    return (
        f"<datasource-dependencies datasource='{datasource}'>"
        + "".join(columns)
        + "</datasource-dependencies>"
    )


def _view(*deps: str) -> str:
    return (
        "<table><view><datasources>"
        "<datasource caption='Sales' name='federated.sales' />"
        "<datasource caption='Other' name='federated.other' />"
        "</datasources>" + "".join(deps) + "</view></table>"
    )


def _twb(sheet_formula: str = _OLD) -> str:
    """Two datasources with a Net Amount each; copies of Sales' one everywhere."""
    net = _NET.format(formula=_OLD)
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'><datasources>"
        "<datasource caption='Sales' name='federated.sales'>"
        f"<connection class='federated' />{_AMOUNT}{net}</datasource>"
        "<datasource caption='Other' name='federated.other'>"
        f"<connection class='federated' />{_AMOUNT}{net}"
        f"{_deps('federated.sales', net)}</datasource>"
        "</datasources><worksheets>"
        "<worksheet name='Sheet 1'>"
        + _view(
            _deps("federated.sales", _NET.format(formula=sheet_formula)),
            _deps("federated.other", net),
        )
        + "</worksheet>"
        "<worksheet name='Sheet 2'>"
        + _view(_deps("federated.sales", _BARE))
        + "</worksheet>"
        "</worksheets><dashboards>"
        f"<dashboard name='Dash'>{_deps('federated.sales', net)}</dashboard>"
        "<dashboard name='Story' type-v2='storyboard'><story-points>"
        "<story-point captured-sheet='Sheet 1' id='1'><currentDeltas>"
        f"<worksheet name='Sheet 1'>{_deps('federated.sales', net)}</worksheet>"
        "</currentDeltas></story-point></story-points></dashboard>"
        "</dashboards></workbook>\n"
    )


_SALES_COPIES = "datasource-dependencies[@datasource='federated.sales']/column"
_PLACES = {
    "sheet": f"worksheets/worksheet[@name='Sheet 1']/table/view/{_SALES_COPIES}",
    "bare sheet": f"worksheets/worksheet[@name='Sheet 2']/table/view/{_SALES_COPIES}",
    "dashboard": f"dashboards/dashboard[@name='Dash']/{_SALES_COPIES}",
    "datasource": f"datasources/datasource[@name='federated.other']/{_SALES_COPIES}",
    "story": f"dashboards/dashboard[@name='Story']//currentDeltas//{_SALES_COPIES}",
    "other field": "datasources/datasource[@name='federated.other']/column[@name='[Calculation_1]']",
    "other copy": (
        "worksheets/worksheet[@name='Sheet 1']/table/view/"
        "datasource-dependencies[@datasource='federated.other']/column"
    ),
}


def _at(path: Path, place: str) -> etree._Element:
    found = _parse_workbook(str(path)).getroot().findall(_PLACES[place])
    assert len(found) == 1, place
    return found[0]


def _formula_at(path: Path, place: str) -> str | None:
    calc = _at(path, place).find("calculation")
    return None if calc is None else calc.get("formula")


def _modify(run_tool: Run, path: Path, formula: str, **more: Any) -> str:
    return run_tool(
        cf.tableau_modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Net Amount",
        new_formula=formula,
        **more,
    )


@pytest.mark.parametrize("place", ["sheet", "dashboard", "datasource"])
def test_copy_gets_the_new_formula(
    write_twb: Callable[[str], Path], run_tool: Run, place: str
) -> None:
    path = write_twb(_twb())
    _modify(run_tool, path, _NEW)
    assert _formula_at(path, place) == _NEW


def test_copy_without_calculation_gets_none(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    _modify(run_tool, path, _NEW)
    assert _at(path, "bare sheet").find("calculation") is None


def test_every_copy_gets_the_new_datatype(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    _modify(run_tool, path, "ROUND([Amount])", new_datatype="integer")
    for place in ("sheet", "bare sheet", "dashboard", "datasource"):
        assert _at(path, place).get("datatype") == "integer", place
    assert _at(path, "bare sheet").find("calculation") is None


def test_without_new_datatype_copies_keep_theirs(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    _modify(run_tool, path, _NEW)
    for place in ("sheet", "bare sheet", "dashboard", "datasource"):
        assert _at(path, place).get("datatype") == "real", place


def test_story_point_copy_stays(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    before = etree.tostring(_at(path, "story"))
    _modify(run_tool, path, _NEW, new_datatype="integer")
    assert etree.tostring(_at(path, "story")) == before


def test_field_of_the_same_name_in_another_datasource_stays(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    before = [etree.tostring(_at(path, p)) for p in ("other field", "other copy")]
    _modify(run_tool, path, _NEW, new_datatype="integer")
    after = [etree.tostring(_at(path, p)) for p in ("other field", "other copy")]
    assert after == before


def test_same_formula_refreshes_an_outdated_copy(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb(sheet_formula="[Amount] / 1.5"))
    _modify(run_tool, path, _OLD)
    assert _formula_at(path, "sheet") == _OLD


def test_sheet_copy_is_valid_after_save(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    name = "[Calculation_0000000000000000001]"
    net = _NET.replace("[Calculation_1]", name).format(formula=_OLD)
    instance = (
        f"<column-instance column='{name}' derivation='Sum' "
        f"name='[sum:{name[1:-1]}:qk]' pivot='key' type='quantitative' />"
    )
    end = "</datasource-dependencies>"
    path = sample(
        ("<extract count", net + "<extract count"),
        (end, net + instance + end),
        (
            "<cols />",
            f"<cols>[federated.07fu49913oy1311csguh715cu05l].[sum:{name[1:-1]}:qk]</cols>",
        ),
    )

    run_tool(
        cf.tableau_modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        filepath=str(path),
        field_name="Net Amount",
        new_formula=_NEW,
    )

    root = _parse_workbook(str(path)).getroot()
    copy = root.find(
        f"worksheets/worksheet/table/view/datasource-dependencies/column[@name='{name}']"
    )
    assert copy is not None
    calc = copy.find("calculation")
    assert calc is not None and calc.get("formula") == _NEW
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply
    assert check_file(path) == []
    assert package_changes(path, SAMPLE) == []
