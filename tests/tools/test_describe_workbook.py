"""describe_workbook without a name: the overview of the workbook."""

import re
import shutil
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from describe_samples import build_dashboard_sample, copy_sample
from llm_test_setups import SAMPLE

from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    describe_workbook,
)
from tableau_local_mcp.workbook_io import _parse_workbook

_DEMO_HEAD = (
    "Saved by Tableau 2026.3.3 (file format 26.3)\n"
    "demo (federated.07fu49913oy1311csguh715cu05l): textscan demo.csv, with extract"
)
_DEMO_SHEET = (
    "Sheet 1: Product; Automatic; label Measure Values (row count, SUM(Amount))"
)


def _describe(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(describe_workbook, DescribeWorkbookInput, file_path=str(path))


def _files_line(path: Path) -> str:
    """The overview line naming the files of a sample .twbx, whose names need no quotes."""
    with zipfile.ZipFile(path) as archive:
        items = [
            f"{info.filename} ({info.file_size:,} bytes)"
            for info in archive.infolist()
            if not info.is_dir()
        ]
    return "Files in the .twbx: " + ", ".join(items)


def test_overview_of_the_sample_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = copy_sample(tmp_path)

    reply = _describe(run_tool, path)

    head = f"{_DEMO_HEAD}\n{_files_line(path)}"
    assert reply == f"{head}\n\n{_DEMO_SHEET}\n\n4 fields", reply


def test_a_twbx_lists_every_file_with_its_size(
    tmp_path: Path,
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    twb = "<workbook version='18.1' />"
    path = make_twbx(
        tmp_path / "sales.twbx",
        {"Data/": b"", "Image/logo.txt": b"keep me", "Data/big, one.csv": b"x" * 1234},
        twb=twb,
    )

    head = _groups(_describe(run_tool, path))[0].splitlines()

    assert head[-1] == (
        f"Files in the .twbx: sales.twb ({len(twb)} bytes), "
        'Image/logo.txt (7 bytes), "Data/big, one.csv" (1,234 bytes)'
    ), head


def test_a_twb_has_no_files_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(_workbook(_sheet("Sheet 1"))))

    assert "Files in" not in reply, reply


def test_the_files_line_names_twenty_files_and_counts_the_rest(
    tmp_path: Path,
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    entries = {f"Image/{i:02d}.png": b"x" for i in range(21)}
    path = make_twbx(tmp_path / "many.twbx", entries)

    line = _groups(_describe(run_tool, path))[0].splitlines()[-1]

    assert line.count(" bytes)") == 20, line
    assert line.endswith("Image/18.png (1 bytes), and 2 more"), line


@pytest.mark.parametrize("change", ["removed", "changed"])
def test_edits_in_memory_are_described_without_the_files_of_another_disk_state(
    tmp_path: Path, run_tool: Callable[..., str], change: str
) -> None:
    path = copy_sample(tmp_path)
    _parse_workbook(str(path)).getroot().set("edited", "yes")
    if change == "removed":
        path.unlink()
    else:
        path.write_bytes(path.read_bytes() + b"\0")

    reply = _describe(run_tool, path)

    assert reply == f"{_DEMO_HEAD}\n\n{_DEMO_SHEET}\n\n4 fields", reply


def test_release_line_of_the_sample_as_shipped(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copy(SAMPLE, path)

    reply = _describe(run_tool, path)

    assert reply.splitlines()[0] == "Saved by Tableau 2026.3.3 (file format 18.1)"


def test_overview_of_the_prepared_dashboard(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = build_dashboard_sample(tmp_path, run_tool)

    reply = _describe(run_tool, path)

    # The sample is not saved, so the files are still those on disk
    assert reply == "\n".join(
        [
            _DEMO_HEAD,
            _files_line(path),
            "",
            'Dashboard Overview "Sales 2025", 1000×800: Regions, Products;'
            " filter Region; click on Regions filters Products",
            "",
            _DEMO_SHEET,
            "Regions: Region × SUM(Amount); Bar; color Product; filters Region",
            "Products: Product × SUM(Amount); Automatic",
            "",
            "4 fields",
        ]
    ), reply


def _sheet(name: str, ds: str = "federated.a", mark: str = "Bar") -> str:
    datasources = "<datasource name='Parameters' />" + (
        f"<datasource name='{ds}' />" if ds else ""
    )
    marks = f"<mark class='{mark}' />" if mark else ""
    return (
        f"<worksheet name='{name}'><table><view><datasources>{datasources}"
        f"</datasources></view><panes><pane>{marks}</pane></panes>"
        "<rows /><cols /></table></worksheet>"
    )


_DATASOURCES = (
    "<datasource name='Parameters' />"
    "<datasource caption='Sales' name='federated.a' />"
    "<datasource caption='Targets' name='federated.b' />"
)


def _workbook(
    sheets: str,
    datasources: str = _DATASOURCES,
    story: str = "",
    windows: str = "",
    actions: str = "",
) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<datasources>{datasources}</datasources>"
        + (f"<actions>{actions}</actions>" if actions else "")
        + f"<worksheets>{sheets}</worksheets>"
        f"<dashboards>{story}</dashboards><windows>{windows}</windows></workbook>\n"
    )


def _groups(reply: str) -> list[str]:
    """Split a reply at its blank lines: head, dashboards, worksheets, count line."""
    return reply.split("\n\n")


def test_every_sheet_is_a_line_with_hidden_mark_and_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook(
        _sheet("Sheet 1")
        + _sheet("Sheet 2", ds="federated.b", mark="Automatic")
        + _sheet("Sheet 3", ds="", mark=""),
        windows="<window class='worksheet' hidden='true' name='Sheet 2' />",
    )

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1].splitlines() == [
        "Sheet 1 (datasource Sales): Bar",
        "Sheet 2 (hidden, datasource Targets): Automatic",
        "Sheet 3: automatic",
    ], groups


def test_one_datasource_is_not_named_on_the_sheet_lines(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    datasources = (
        "<datasource name='Parameters' />"
        "<datasource caption='Sales' name='federated.a' />"
    )
    twb = _workbook(
        _sheet("Sheet 1") + _sheet("Sheet 2"),
        datasources,
        windows="<window class='worksheet' hidden='1' name='Sheet 2' />",
    )

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1].splitlines() == ["Sheet 1: Bar", "Sheet 2 (hidden): Bar"], groups


def test_equal_captions_show_the_internal_names(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    datasources = (
        "<datasource caption='Sales' name='federated.a' />"
        "<datasource caption='Sales' name='federated.b' />"
    )
    twb = _workbook(
        _sheet("Sheet 1") + _sheet("Sheet 2", ds="federated.b"), datasources
    )

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1].splitlines() == [
        "Sheet 1 (datasource Sales (federated.a)): Bar",
        "Sheet 2 (datasource Sales (federated.b)): Bar",
    ], groups


def _dashboard(name: str, sheets: int = 1, inner: str = "") -> str:
    zones = "".join(
        f"<zone h='100' id='{i + 3}' name='Sheet 1' w='100' x='0' y='0' />"
        for i in range(sheets)
    )
    return (
        f"<dashboard name='{name}'>{inner}<size maxheight='800' maxwidth='1300'"
        " minheight='800' minwidth='1300' /><zones><zone h='100000' id='2'"
        f" type-v2='layout-basic' w='100000' x='0' y='0'>{zones}</zone></zones>"
        "</dashboard>"
    )


def _story(captured: str, copy: str) -> str:
    return (
        "<dashboard name='Story 1' type='storyboard'><zones><zone id='1'>"
        f"<flipboard><story-points><story-point captured-sheet='{captured}' id='1'>"
        f"{copy}</story-point></story-points></flipboard></zone></zones></dashboard>"
    )


def test_copies_nested_in_a_story_are_not_listed(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    story = _story("Overview", _sheet("Story Copy") + _dashboard("Story Dash"))
    twb = _workbook(_sheet("Sheet 1"), story=_dashboard("Overview", 2) + story)

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1:3] == [
        "Dashboard Overview, 1300×800: Sheet 1\nStory Story 1, automatic: Overview",
        "Sheet 1 (datasource Sales): Bar",
    ], groups
    assert "Story Copy" not in "".join(groups)
    assert "Story Dash" not in "".join(groups)


_TITLE = (
    "<layout-options><title><formatted-text><run>Sales 2025</run></formatted-text>"
    "</title></layout-options>"
)


def test_title_only_with_a_title_zone(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    with_zone = _dashboard("Shown", inner=_TITLE).replace(
        "</zone></zones>",
        "<zone h='100' id='9' type-v2='title' w='100' x='0' y='0' /></zone></zones>",
    )
    twb = _workbook(
        _sheet("Sheet 1"), story=_dashboard("Unshown", inner=_TITLE) + with_zone
    )

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1].splitlines() == [
        "Dashboard Unshown, 1300×800: Sheet 1",
        'Dashboard Shown "Sales 2025", 1300×800: Sheet 1',
    ], groups


def test_a_name_with_a_comma_is_quoted_in_the_dashboard_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    board = _dashboard("Board").replace("name='Sheet 1'", "name='Sales, net'")
    twb = _workbook(_sheet("Sales, net"), story=board)

    groups = _groups(_describe(run_tool, write_twb(twb)))

    assert groups[1] == 'Dashboard Board, 1300×800: "Sales, net"', groups


def test_many_sheets_stop_after_a_complete_line_and_name_the_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = "".join(
        f"<worksheet name='Sheet {i}'><table><rows /><cols /></table></worksheet>"
        for i in range(950)
    )
    twb = (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<worksheets>{sheets}</worksheets></workbook>\n"
    )

    lines = _describe(run_tool, write_twb(twb)).splitlines()

    assert re.fullmatch(r"\d+ of 950 shown, filter by sheet_name", lines[-1]), lines[-1]
    shown = int(lines[-1].split()[0])
    assert lines[:2] == ["File format 18.1", ""], lines[:2]
    assert lines[-3:-1] == ["", "0 fields"], lines[-3:]
    assert lines[2:-3] == [f"Sheet {i}: automatic" for i in range(shown)]


def test_many_dashboards_leave_the_worksheets_and_counts_shown(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    names = [f"Dashboard {i:04d}" for i in range(1_000)]
    twb = _workbook(_sheet("Sheet 1"), story="".join(_dashboard(n) for n in names))

    lines = _describe(run_tool, write_twb(twb)).splitlines()

    match = re.fullmatch(r"(\d+) of 1001 shown, filter by sheet_name", lines[-1])
    assert match, lines[-1]
    assert lines[-5:-1] == [
        "",
        "Sheet 1 (datasource Sales): Bar",
        "",
        "0 fields",
    ], lines[-5:]
    start = lines.index("") + 1
    boards = lines[start:-5]
    assert boards == [f"Dashboard {n}, 1300×800: Sheet 1" for n in names[: len(boards)]]
    assert int(match.group(1)) == len(boards) + 1


def test_empty_workbook_says_so(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(_workbook("")))

    assert _groups(reply)[1:] == ["No worksheets, dashboards or actions.", "0 fields"]


_FIELDS_TWB = """<?xml version='1.0' encoding='utf-8'?>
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


def test_overview_counts_fields_and_parameters_and_ignores_worksheet_references(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _describe(run_tool, write_twb(_FIELDS_TWB))

    assert reply == (
        "File format 18.1\n"
        "Sales (federated.sales): no connection, 2 calculated fields\n"
        "\n"
        "Sheet 1: automatic\n"
        "\n"
        "3 fields, 2 of them calculated; 1 parameter"
    ), reply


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


def _federated(*connections: str) -> str:
    named = "".join(
        f"<named-connection name='c{i}'>{c}</named-connection>"
        for i, c in enumerate(connections)
    )
    return (
        f"<connection class='federated'><named-connections>{named}"
        "</named-connections></connection>"
    )


def _sources(datasources: str, rest: str = "<worksheets />") -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<datasources>{datasources}</datasources>{rest}</workbook>"
    )


def _datasource_lines(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], inner: str
) -> list[str]:
    ds = f"<datasource caption='Sales' name='federated.x'>{inner}</datasource>"
    head = _groups(_describe(run_tool, write_twb(_sources(ds))))[0].splitlines()
    assert head[0] == "File format 18.1", head
    return head[1:]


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
def test_datasource_line(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    inner: str,
    expected: list[str],
) -> None:
    assert _datasource_lines(write_twb, run_tool, inner) == expected


def test_overview_of_a_full_workbook(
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

    reply = _describe(run_tool, write_twb(_sources(datasources, rest)))

    assert reply == (
        "File format 18.1\n"
        "Sales (federated.sales): with extract, 2 calculated fields\n"
        "  postgres db.example.com:5432 sales\n"
        "  textscan orders.csv\n"
        "Sales: excel-direct b.xlsx\n"
        "\n"
        "Dashboard Dash, automatic\n"
        "Story Story 1, automatic: Dash\n"
        "\n"
        "Sheet 1: no view\n"
        "Sheet 2: no view\n"
        "\n"
        "3 fields, 2 of them calculated; 2 parameters"
    ), reply


def test_overview_hides_secrets_and_user_folders(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    ds = f"<datasource caption='Sales' name='federated.x'>{_SECRET_CONNECTION}</datasource>"

    reply = _describe(run_tool, write_twb(_sources(ds)))

    assert "Sales (federated.x): textscan a.csv" in reply.splitlines(), reply
    assert "marker" not in reply, reply


def test_overview_hides_embedded_secrets(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    ds = (
        "<datasource caption='Sales' name='federated.x'>"
        "<repository-location id='Sales' site='u:marker@host' />"
        "<connection class='sqlproxy' "
        "server='postgresql://u:marker@tableau.example.com' "
        "dbname='Sales' server-ds-friendly-name='Sales;pwd=marker' />"
        "</datasource>"
    )

    reply = _describe(run_tool, write_twb(_sources(ds)))

    assert (
        "Sales (federated.x): published datasource Sales, tableau.example.com"
        in reply.splitlines()
    ), reply
    assert "marker" not in reply, reply
