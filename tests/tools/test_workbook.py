"""Tests for the tools in tools/workbook.py."""

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp.models_common import DatasourceSelector, ReadWorkbookInput
from tableau_local_mcp.tools import formatting
from tableau_local_mcp.tools import workbook as wb
from tableau_local_mcp.workbook_io import _parse_workbook

_SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <column caption='Top N' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
      </column>
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <connection class='federated' />
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Double' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 2' />
      </column>
      <column caption='Triple' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 3' />
      </column>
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

# Every secret or user folder in it holds the text "marker"; no reply may show it.
_SECRET_CONNECTION = (
    "<connection class='federated'><named-connections>"
    "<named-connection caption='Orders' name='textscan.1'>"
    "<connection class='textscan' username='marker' password='marker' "
    "token='marker' oauth-config-id='marker' odbc-connect-string-extras='marker' "
    "one-time-sql='marker' directory='marker' schema='marker' warehouse='marker' "
    "filename='C:\\Users\\marker\\a.csv' />"
    "</named-connection></named-connections></connection>"
)


def _structure(write_twb: Callable[[str], Path], run_tool: Callable[..., str]) -> str:
    path = write_twb(_TWB)
    return run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )


def test_structure_lists_parameters_apart_and_ignores_worksheet_references(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _structure(write_twb, run_tool)

    assert reply == (
        "File format 18.1\n"
        "Datasources (1):\n"
        "Sales (federated.sales): no connection, 2 calculated fields\n"
        "Worksheets (1):\n"
        "Sheet 1\n"
        "Parameters (1):\n"
        "Top N (integer)"
    ), reply


def test_structure_of_the_sample_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copy(_SAMPLE, path)

    reply = run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )

    assert reply == (
        "Saved by Tableau 2026.3.3 (file format 18.1)\n"
        "Datasources (1):\n"
        "demo (federated.07fu49913oy1311csguh715cu05l): textscan demo.csv, "
        "with extract\n"
        "Worksheets (1):\n"
        "Sheet 1"
    ), reply


def _federated(*connections: str) -> str:
    named = "".join(
        f"<named-connection name='c{i}'>{c}</named-connection>"
        for i, c in enumerate(connections)
    )
    return (
        f"<connection class='federated'><named-connections>{named}"
        "</named-connections></connection>"
    )


def _workbook(datasources: str, rest: str = "<worksheets />") -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<datasources>{datasources}</datasources>{rest}</workbook>"
    )


def _datasource_lines(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], inner: str
) -> list[str]:
    ds = f"<datasource caption='Sales' name='federated.x'>{inner}</datasource>"
    path = write_twb(_workbook(ds))
    reply = run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )
    lines = reply.splitlines()
    assert lines[1] == "Datasources (1):", reply
    assert lines[-1] == "Worksheets (0):", reply
    return lines[2:-1]


@pytest.mark.parametrize(
    ("inner", "expected"),
    [
        pytest.param(
            _federated(
                "<connection class='postgres' server='db.example.com' port='5432' "
                "dbname='sales' />"
            ),
            ["Sales (federated.x): postgres db.example.com:5432 sales"],
            id="database",
        ),
        pytest.param(
            _federated(
                "<connection class='textscan' filename='a.csv' />",
                "<connection class='postgres' server='db' dbname='sales' />",
            ),
            ["Sales (federated.x):", "  textscan a.csv", "  postgres db sales"],
            id="join",
        ),
        pytest.param(
            "<connection class='excel-direct' filename='Data/b.xlsx' />",
            ["Sales (federated.x): excel-direct Data/b.xlsx"],
            id="direct",
        ),
        pytest.param("", ["Sales (federated.x): no connection"], id="none"),
        pytest.param(
            "<repository-location id='Sales' site='Marketing' />"
            "<connection class='sqlproxy' server='tableau.example.com' dbname='Sales' "
            "server-ds-friendly-name='Sales' />",
            [
                "Sales (federated.x): published datasource Sales, "
                "tableau.example.com, site Marketing"
            ],
            id="published",
        ),
        pytest.param(
            "<extract enabled='true'><connection class='hyper' dbname='x.hyper' />"
            "</extract>",
            ["Sales (federated.x): extract only"],
            id="extract-only",
        ),
        pytest.param(
            _federated("<connection class='textscan' filename='a.csv' />")
            + "<extract enabled='0'><connection class='hyper' dbname='x.hyper' />"
            "</extract>",
            ["Sales (federated.x): textscan a.csv, extract switched off"],
            id="extract-off",
        ),
        pytest.param(
            "<connection class='hyper' dbname='C:\\Users\\marker\\x.hyper' />",
            ["Sales (federated.x): hyper x.hyper"],
            id="absolute-dbname",
        ),
    ],
)
def test_structure_datasource_line(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    inner: str,
    expected: list[str],
) -> None:
    assert _datasource_lines(write_twb, run_tool, inner) == expected


def test_structure_of_a_full_workbook(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    datasources = (
        "<datasource hasconnection='false' inline='true' name='Parameters'>"
        "<column caption='Top N' datatype='integer' name='[Parameter 1]'>"
        "<calculation class='tableau' formula='10' /></column>"
        "<column datatype='string' name='[Parameter 2]'>"
        "<calculation class='tableau' formula='\"East\"' /></column>"
        "</datasource>"
        "<datasource caption='Sales' name='federated.sales'>"
        + _federated(
            "<connection class='postgres' server='db.example.com' port='5432' "
            "dbname='sales' />",
            "<connection class='textscan' filename='orders.csv' />",
        )
        + "<column name='[Amount]' />"
        "<column name='[Double]'><calculation class='tableau' formula='[Amount]*2' />"
        "</column>"
        "<column name='[Amount (bin)]'><calculation class='bin' formula='[Amount]' "
        "size-parameter='[Parameters].[Parameter 1]' /></column>"
        "<extract enabled='true'><connection class='hyper' dbname='x.hyper' />"
        "</extract>"
        "</datasource>"
        "<datasource name='Sales'>"
        "<connection class='excel-direct' filename='b.xlsx' /></datasource>"
    )
    rest = (
        "<worksheets><worksheet name='Sheet 1' /><worksheet name='Sheet 2' />"
        "</worksheets>"
        "<dashboards><dashboard name='Dash' />"
        "<dashboard name='Story 1' type='storyboard'><zones><zone><flipboard>"
        "<story-points><story-point captured-sheet='Dash' id='1'><capturedDeltas>"
        "<worksheet name='Sheet 1' /><dashboard name='Dash' />"
        "</capturedDeltas></story-point></story-points>"
        "</flipboard></zone></zones></dashboard></dashboards>"
    )
    path = write_twb(_workbook(datasources, rest))

    reply = run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )

    assert reply == (
        "File format 18.1\n"
        "Datasources (2):\n"
        "Sales (federated.sales): with extract, 2 calculated fields\n"
        "  postgres db.example.com:5432 sales\n"
        "  textscan orders.csv\n"
        "Sales: excel-direct b.xlsx\n"
        "Worksheets (2):\n"
        "Sheet 1\n"
        "Sheet 2\n"
        "Dashboards (2):\n"
        "Dash\n"
        "Story 1\n"
        "Parameters (2):\n"
        "Top N (integer)\n"
        "[Parameter 2] (string)"
    ), reply


def test_structure_hides_secrets_and_user_folders(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    ds = f"<datasource caption='Sales' name='federated.x'>{_SECRET_CONNECTION}</datasource>"
    path = write_twb(_workbook(ds))

    reply = run_tool(
        wb.tableau_read_workbook_structure, ReadWorkbookInput, filepath=str(path)
    )

    assert "Sales (federated.x): textscan a.csv" in reply.splitlines(), reply
    assert "marker" not in reply, reply


def _amount_row(reply: str) -> str:
    return next(line for line in reply.splitlines() if "| Amount |" in line)


def test_list_fields_shows_the_format_written_by_format_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Amount",
        format_string="$#,##0",
    )
    assert not reply.startswith("Error"), reply

    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert _amount_row(reply).endswith("| `$#,##0` |"), reply


def test_list_fields_reads_the_format_child_of_older_workbooks(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    old_column = (
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
        "type='quantitative'><format attr='format-string' value='0.0%' /></column>"
    )
    twb = _TWB.replace(
        "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
        "type='quantitative' />",
        old_column,
    )
    assert old_column in twb
    path = write_twb(twb)

    reply = run_tool(
        wb.tableau_list_fields,
        DatasourceSelector,
        filepath=str(path),
        datasource_name="Sales",
    )

    assert _amount_row(reply).endswith("| `0.0%` |"), reply


def test_modify_connection_refuses_several_named_connections(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    federated = (
        "<connection class='federated'><named-connections>"
        "<named-connection caption='Orders' name='textscan.1'>"
        "<connection class='textscan' filename='a.csv' /></named-connection>"
        "<named-connection name='excel.2'>"
        "<connection class='excel-direct' filename='b.xlsx' /></named-connection>"
        "</named-connections></connection>"
    )
    twb = _TWB.replace("<connection class='federated' />", federated)
    assert federated in twb
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = run_tool(
        wb.tableau_modify_connection,
        wb.ModifyConnectionInput,
        filepath=str(path),
        datasource_name="Sales",
        filename="c.csv",
    )

    assert reply.startswith("Error"), reply
    assert "Orders, excel.2" in reply, reply
    assert etree.tostring(_parse_workbook(str(path))) == before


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

    reply = _rename(run_tool, path, "demo", "Again")
    assert reply.startswith("Error"), reply
    assert "not found" in reply, reply
    assert "Sales" in reply, reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6

    reply = _rename(run_tool, path, "Sales", "")
    assert reply.startswith("Error"), reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6


def test_rename_leaves_other_datasource_untouched(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Sales")

    assert not reply.startswith("Error"), reply
    assert _captions(path, "federated.costs") == ["Costs", "Costs"]


def test_rename_keeps_named_connection_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Sales")

    assert not reply.startswith("Error"), reply
    named = _parse_workbook(str(path)).getroot().find(".//named-connection")
    assert named is not None
    assert named.get("caption") == "demo"


@pytest.mark.parametrize(
    ("datasource_name", "new_caption"),
    [
        ("Nope", "Sales"),
        ("demo", ""),
        ("demo", "   "),
        ("demo", "Parameters"),
        ("demo", "parameters"),
        ("demo", "costs"),
        ("demo", "FEDERATED.COSTS"),
    ],
)
def test_rename_refusal_leaves_cache_unchanged(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    datasource_name: str,
    new_caption: str,
) -> None:
    path = write_twb(_RENAME_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = _rename(run_tool, path, datasource_name, new_caption)

    assert reply.startswith("Error"), reply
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

    reply = _rename(run_tool, path, "demo", "Sales")
    assert reply.startswith("Error"), reply
    assert etree.tostring(_parse_workbook(str(path))) == before

    reply = _rename(run_tool, path, "federated.costs", "Costs 2")
    assert not reply.startswith("Error"), reply
    assert _captions(path, "federated.costs") == ["Costs 2", "Costs 2"]


def test_rename_to_same_name_repairs_stale_references(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "demo")

    assert not reply.startswith("Error"), reply
    assert _captions(path, "federated.demo") == ["demo"] * 6


def test_rename_changes_case(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "Demo")

    assert not reply.startswith("Error"), reply
    assert _captions(path, "federated.demo") == ["Demo"] * 6


def test_rename_strips_new_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_RENAME_TWB)

    reply = _rename(run_tool, path, "demo", "  Sales  ")

    assert not reply.startswith("Error"), reply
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

    assert not reply.startswith("Error"), reply
    assert _captions(path, "federated.demo") == ["Sales"] * 6


def _modify(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    connection: str,
    **changes: str,
) -> str:
    twb = _TWB.replace("<connection class='federated' />", connection)
    assert connection in twb
    path = write_twb(twb)
    return run_tool(
        wb.tableau_modify_connection,
        wb.ModifyConnectionInput,
        filepath=str(path),
        datasource_name="Sales",
        **changes,
    )


def test_modify_connection_reply_hides_user_name_and_folders(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _modify(
        write_twb,
        run_tool,
        _SECRET_CONNECTION,
        username="marker2",
        filename="D:\\marker2\\b.csv",
    )

    assert reply.startswith("Modified connection for datasource 'Sales':"), reply
    assert "- username changed" in reply, reply
    assert "- filename: `a.csv` → `b.csv`" in reply, reply
    assert "marker" not in reply, reply


def test_modify_connection_path_that_cuts_to_nothing_is_only_named(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    connection = "<connection class='textscan' filename='C:\\Users\\folder\\' />"

    reply = _modify(write_twb, run_tool, connection, filename="b.csv")

    assert "- filename changed" in reply, reply
    assert "folder" not in reply, reply


def test_modify_connection_empty_old_value_is_not_set(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    connection = "<connection class='postgres' server='db' port='' />"

    reply = _modify(write_twb, run_tool, connection, port="5432")

    assert "- port: `(not set)` → `5432`" in reply, reply
