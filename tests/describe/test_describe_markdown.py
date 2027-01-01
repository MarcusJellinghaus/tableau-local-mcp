"""The Markdown of the command describe: sections, order, secrets and stable output."""

import asyncio
import difflib
import io
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from check_samples import SAMPLE, replace_once, sample_xml
from describe_samples import (
    build_annotation_sample,
    build_field_parts_sample,
    organize_folder,
)
from lxml import etree
from set_samples import MIXED, set_group, union_filter

from tableau_local_mcp.describe.command import run
from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    add_calculated_field,
)
from tableau_local_mcp.tools.workbook import SaveWorkbookInput, save_workbook
from tableau_local_mcp.twb_writer import xml_parser
from tableau_local_mcp.workbook_io import _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
EXTRACT = "<extract count"
CONNECTION = (
    "<connection class='textscan' directory='.' filename='demo.csv' password=''"
    " server='' />"
)

SAMPLE_TEXT = """# demo.twbx

Saved by Tableau 2026.3.3, file format 18.1

## Datasource demo
- connection: textscan demo.csv
- extract: on

### Fields
- Amount: measure, real
- Order Date: dimension, date
- Product: dimension, string
- Region: dimension, string

## Worksheet Sheet 1
- rows: Product
- marks: Automatic
- label: Measure Values (row count, SUM(Amount))
- tooltip: default
"""


def _markdown(xml: str, title: str = "demo.twbx") -> str:
    root = etree.parse(io.BytesIO(xml.encode("utf-8")), xml_parser()).getroot()
    return _describe_markdown(root, title)


def _with(*replacements: tuple[str, str]) -> str:
    xml = sample_xml()
    for old, new in replacements:
        xml = replace_once(xml, old, new)
    return xml


def _column(caption: str, name: str, body: str = "", datatype: str = "real") -> str:
    role = "measure" if datatype == "real" else "dimension"
    kind = "quantitative" if datatype == "real" else "ordinal"
    return (
        f"<column caption='{caption}' datatype='{datatype}' name='{name}'"
        f" role='{role}' type='{kind}'>{body}</column>"
    )


def _calc(caption: str, name: str, formula: str) -> str:
    return _column(
        caption, name, f"<calculation class='tableau' formula='{formula}' />"
    )


def _describe(path: Path, capsys: pytest.CaptureFixture[str]) -> str:
    assert run([str(path)]) == 0
    return capsys.readouterr().out


def test_sections_of_the_sample() -> None:
    assert _markdown(sample_xml()) == SAMPLE_TEXT


def test_order_by_name_and_repeated_captions() -> None:
    second = replace_once(
        sample_xml(),
        f"<datasource caption='demo' inline='true' name='{DS}'",
        "<datasource caption='demo' inline='true' name='federated.000'",
    )
    start = second.index("<datasource caption='demo' inline='true'")
    end = second.index("</datasource>", start) + len("</datasource>")
    other = second[start:end]
    alpha = other.replace(
        "caption='demo' inline='true' name='federated.000'",
        "caption='alpha' inline='true' name='federated.001'",
        1,
    )
    xml = _with(
        # Last in the file, first by name
        ("</datasources>", f"{other}{alpha}</datasources>"),
        (
            EXTRACT,
            _calc("Zeta", "[Calculation_2]", "1")
            + _calc("Amount", "[Calculation_1]", "[Amount] * 2")
            + EXTRACT,
        ),
    )
    text = _markdown(xml)

    headings = [line for line in text.splitlines() if line.startswith("## Data")]
    assert headings == [
        "## Datasource alpha",
        "## Datasource demo (federated.000)",
        f"## Datasource demo ({DS})",
    ]
    own = text[text.index(f"## Datasource demo ({DS})") :]
    assert own.split("### Fields\n")[1].split("\n\n")[0].splitlines() == [
        "- Amount [Amount]: measure, real",
        "- Amount [Calculation_1]: calculated measure, real",
        "- Order Date: dimension, date",
        "- Product: dimension, string",
        "- Region: dimension, string",
        "- Zeta: calculated measure, real",
    ]
    calcs = own.split("### Calculated fields\n")[1].split("\n\n")[0]
    assert calcs.splitlines() == [
        "#### Amount [Calculation_1]",
        "- real",
        "```",
        "[Amount] * 2",
        "```",
        "#### Zeta",
        "- real",
        "```",
        "1",
        "```",
    ]


def _add_and_save(path: Path, name: str, formula: str) -> None:
    reply = asyncio.run(
        add_calculated_field(
            AddCalculatedFieldInput(
                file_path=str(path), field_name=name, formula=formula
            )
        )
    )
    assert reply.startswith("Added"), reply
    saved = asyncio.run(
        save_workbook(SaveWorkbookInput(file_path=str(path), create_backup=False))
    )
    assert saved == "Workbook saved.", saved


def test_same_text_for_two_copies_saved_by_the_server(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    texts = []
    for folder in ("one", "two"):
        (tmp_path / folder).mkdir()
        path = tmp_path / folder / "demo.twbx"
        shutil.copyfile(SAMPLE, path)
        _add_and_save(path, "Net Amount", "[Amount] / 1.19")
        texts.append(_describe(path, capsys))

    assert texts[0] == texts[1]
    assert "- Net Amount: calculated measure, real\n" in texts[0]


def test_one_new_field_gives_a_small_diff(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    _add_and_save(path, "Net Amount", "[Amount] / 1.19")
    before = _describe(path, capsys).splitlines()
    _add_and_save(path, "Tax", "[Amount] * 0.19")
    after = _describe(path, capsys).splitlines()

    diff = list(difflib.ndiff(before, after))
    removed = [line for line in diff if line.startswith("- ")]
    added = [line[2:] for line in diff if line.startswith("+ ")]
    assert removed == []
    assert len(added) <= 6
    assert "- Tax: calculated measure, real" in added
    assert "#### Tax" in added


def test_connection_secrets_and_initial_sql_are_not_shown() -> None:
    secret_conn = (  # nosec B105  # fake credentials, test data
        "<named-connection caption='token=abc123' name='sqlserver.x'>"
        "<connection class='sqlserver' dbname='Sales'"
        " one-time-sql='SET pw = 42' server='db.example.com?password=hunter2'"
        " username='marcus' /></named-connection>"
    )
    query = (
        "<relation connection='sqlserver.x' name='Orders' type='text'>"
        "SELECT *\nFROM orders\nWHERE a &lt; 2</relation>"
    )
    xml = _with(
        (
            CONNECTION,
            "<connection class='textscan' directory='.'"
            " filename='C:/Users/marcus/pwd=hunter2.csv' password='' server='' />",
        ),
        ("</named-connection>", f"</named-connection>{secret_conn}"),
        ("</named-connections>", f"</named-connections>{query}"),
    )
    text = _markdown(xml)

    for secret in ("abc123", "hunter2", "marcus", "SET pw", "token="):
        assert secret not in text
    assert "- Initial SQL (sqlserver.x): set, text not shown\n" in text
    assert (
        "#### Orders (sqlserver.x)\n```sql\nSELECT *\nFROM orders\nWHERE a < 2\n```\n"
        in text
    )


def test_sets_bins_and_parameters() -> None:
    parameters = (
        "<datasource hasconnection='false' inline='true' name='Parameters'"
        " version='18.1'>"
        "<column caption='Target' datatype='real' name='[Parameter 1]'"
        " param-domain-type='range' role='measure' type='quantitative' value='10'>"
        "<calculation class='tableau' formula='10' />"
        "<range granularity='5' max='100' min='0' /></column>"
        "<column caption='Level' datatype='string' name='[Parameter 2]'"
        " param-domain-type='list' role='dimension' type='nominal' value='&quot;Low&quot;'>"
        "<calculation class='tableau' formula='&quot;Low&quot;' />"
        "<members><member value='&quot;Low&quot;' /><member value='&quot;High&quot;' />"
        "</members></column></datasource>"
    )
    net = _calc("Net Amount", "[Calculation_1]", "[Amount] / 1.19")
    net_bin = _column(
        "Net (bin)",
        "[Net (bin)]",
        "<calculation class='bin' decimals='0' formula='[Calculation_1]' peg='0'"
        " size='10' />",
        datatype="integer",
    )
    manual = set_group("East Coast", union_filter('"West"', '"East"', '"North"'))
    top = set_group(
        "Top Regions",
        "<groupfilter count='10' end='top' function='end' units='records'>"
        "<groupfilter direction='DESC' expression='SUM([Calculation_1])'"
        " function='order'><groupfilter function='level-members' level='[Region]' />"
        "</groupfilter></groupfilter>",
    )
    xml = _with(
        ("<datasources>", f"<datasources>{parameters}"),
        (EXTRACT, net + net_bin + manual + top + EXTRACT),
    )
    text = _markdown(xml)

    assert "#### Net (bin)\n- integer, bin of Net Amount, size 10\n" in text
    assert text.split("### Sets\n")[1].split("\n\n")[0].splitlines() == [
        "- East Coast: manual, field Region",
        "  - East",
        "  - North",
        "  - West",
        "- Top Regions: top 10 of Region by SUM([Net Amount])",
    ]
    assert (
        "\n\n## Parameters\n"
        '- Level: string, value "Low", list\n'
        "  - Low\n"
        "  - High\n"
        "- Target: real, value 10, range 0 to 100, step 5\n"
        "\n## Worksheet Sheet 1\n"
    ) in text
    assert "Calculation_1" not in text


def test_a_set_that_also_holds_ranges_names_its_field() -> None:
    xml = _with((EXTRACT, set_group("Mix", MIXED) + EXTRACT))

    assert "- Mix: manual, field Region, also holds ranges\n" in _markdown(xml)


def _block(text: str, heading: str) -> list[str]:
    return text.split(f"{heading}\n")[1].split("\n\n")[0].splitlines()


def _prepared_text(path: Path) -> str:
    return _describe_markdown(_parse_workbook(str(path)).getroot(), "demo.twbx")


def test_field_parts_of_the_prepared_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    text = _prepared_text(build_field_parts_sample(tmp_path, run_tool))

    assert _block(text, "### Fields") == [
        "- Amount: measure, real, hidden",
        '  - description: "Amount in EUR"',
        "- Order Date: dimension, date, hidden, folder Geography",
        "- Product: dimension, string",
        "- Region: dimension, string, folder Geography",
        '  - description: "Sales region of the order"',
        "  - alias East → Eastern",
        "  - alias West → Western",
        "- Region Group: calculated dimension, string",
        "- Places: hierarchy of Region, Product, folder Geography",
    ]
    assert _block(text, "### Calculated fields") == [
        "#### Region Group",
        "- string, group of Region",
        "- East+",
        "  - East",
        "  - North",
        "- Other",
    ]
    assert _block(text, "## Parameters") == [
        '- Level: string, value "Low", list',
        "  - Low",
        "  - High",
        "  - alias High → Hoch",
        "  - alias Low → Niedrig",
    ]


def test_organizing_the_folder_again_in_another_order_changes_nothing(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = build_field_parts_sample(tmp_path, run_tool)
    before = _prepared_text(path)

    organize_folder(run_tool, path, ["Order Date", "Region"])

    assert _prepared_text(path) == before


def _parts_xml(
    *,
    hidden: str = "true",
    description: str = "Sales region",
    alias: str = "Eastern",
    folder: str = "Geography",
    member: str = "North",
    hierarchy: str = "Places",
    parameter_alias: str = "Hoch",
) -> str:
    # Aliases, groups and group members stand in the file unsorted
    region = (
        f"<column caption='Region' datatype='string' hidden='{hidden}' name='[Region]'"
        " role='dimension' type='nominal'><aliases>"
        "<alias key='&quot;West&quot;' value='Western' />"
        f"<alias key='&quot;East&quot;' value='{alias}' /></aliases>"
        f"<desc><formatted-text><run>{description}</run></formatted-text></desc>"
        "</column>"
    )
    group = (
        "<column caption='Region Group' datatype='string' name='[Region Group]'"
        " role='dimension' type='nominal'>"
        "<calculation class='categorical-bin' column='[Region]' new-bin='true'>"
        "<bin value='&quot;West+&quot;'><value>&quot;West&quot;</value></bin>"
        f"<bin value='&quot;East+&quot;'><value>&quot;{member}&quot;</value>"
        "<value>&quot;East&quot;</value></bin></calculation></column>"
    )
    places = (
        f"<drill-paths><drill-path name='{hierarchy}'><field>[Region]</field>"
        "<field>[Product]</field></drill-path></drill-paths>"
        f"<folders-common><folder name='{folder}'>"
        "<folder-item name='[Region]' type='field' />"
        f"<folder-item name='[{hierarchy}]' type='drillpath' /></folder></folders-common>"
    )
    parameters = (
        "<datasource hasconnection='false' inline='true' name='Parameters'"
        " version='18.1'><column caption='Level' datatype='string'"
        " name='[Parameter 1]' param-domain-type='list' role='dimension'"
        " type='nominal' value='&quot;Low&quot;'>"
        "<calculation class='tableau' formula='&quot;Low&quot;' />"
        f"<aliases><alias key='&quot;High&quot;' value='{parameter_alias}' /></aliases>"
        "<members><member value='&quot;Low&quot;' /><member value='&quot;High&quot;' />"
        "</members></column></datasource>"
    )
    return _with(
        ("<datasources>", f"<datasources>{parameters}"),
        (EXTRACT, region + group + places + EXTRACT),
    )


def test_new_parts_are_listed_sorted_by_value() -> None:
    text = _markdown(_parts_xml())

    assert _block(text, "### Fields") == [
        "- Amount: measure, real",
        "- Order Date: dimension, date",
        "- Product: dimension, string",
        "- Region: dimension, string, hidden, folder Geography",
        '  - description: "Sales region"',
        "  - alias East → Eastern",
        "  - alias West → Western",
        "- Region Group: calculated dimension, string",
        "- Places: hierarchy of Region, Product, folder Geography",
    ]
    assert _block(text, "### Calculated fields")[2:] == [
        "- East+",
        "  - East",
        "  - North",
        "- West+",
        "  - West",
    ]
    assert _block(text, "## Parameters")[-1] == "  - alias High → Hoch"


def test_a_hierarchy_outside_a_folder_is_shown_and_shares_no_folder() -> None:
    # A hierarchy named like the field Region, which is in the folder Geography
    loose = (
        "<drill-paths><drill-path name='Region'><field>[Product]</field>"
        "</drill-path></drill-paths><folders-common><folder name='Geography'>"
        "<folder-item name='[Region]' type='field' /></folder></folders-common>"
    )
    fields = _block(_markdown(_with((EXTRACT, loose + EXTRACT))), "### Fields")

    assert fields[-1] == "- Region: hierarchy of Product"
    assert "- Region: dimension, string, folder Geography" in fields


@pytest.mark.parametrize(
    ("change", "line"),
    [
        ({"hidden": "false"}, "- Region: dimension, string, hidden, folder Geography"),
        ({"description": "Sales area"}, '  - description: "Sales region"'),
        ({"alias": "Ost"}, "  - alias East → Eastern"),
        ({"folder": "Areas"}, "- Region: dimension, string, hidden, folder Geography"),
        ({"member": "South"}, "  - North"),
        (
            {"hierarchy": "Spots"},
            "- Places: hierarchy of Region, Product, folder Geography",
        ),
        ({"parameter_alias": "Oben"}, "  - alias High → Hoch"),
    ],
    ids=["hidden", "description", "alias", "folder", "member", "hierarchy", "param"],
)
def test_each_new_part_changes_the_output(change: dict[str, Any], line: str) -> None:
    before = _markdown(_parts_xml()).splitlines()
    after = _markdown(_parts_xml(**change)).splitlines()

    assert line in before
    assert line not in after


def test_a_dependency_copy_with_another_caption_and_description_is_not_read() -> None:
    copy = (
        f"<datasource-dependencies datasource='{DS}'>"
        "<column caption='Copied Region' datatype='string' name='[Region]'"
        " role='dimension' type='nominal'><desc><formatted-text>"
        "<run>Copied text</run></formatted-text></desc></column>"
        "</datasource-dependencies>"
    )
    text = _markdown(_with(("<object-graph>", f"{copy}<object-graph>")))

    assert "- Region: dimension, string" in _block(text, "### Fields")
    assert "Copied" not in text


def _annotation_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("- annotation")]


def test_annotations_of_the_prepared_workbook(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = build_annotation_sample(tmp_path, run_tool)
    root = _parse_workbook(str(path)).getroot()
    text = _describe_markdown(root, "demo.twbx")

    assert _annotation_lines(text) == [
        '- annotation area: "Peak in March"',
        '- annotation point: "Return wave"',
        '- annotation mark: "Top seller"',
        '- annotation area: "Total SUM(Amount) so far"',
        '- annotation area: "Open report"',
    ]
    assert "## Story Story" in text
    for hidden in ("4711", "-37", "Widget-9931", "secret.example", "Story note"):
        assert hidden not in text

    for anno in root.iter("annotation"):
        anno.set("id", f"{anno.get('id')}5")
    assert _describe_markdown(root, "demo.twbx") == text

    run = next(r for r in root.iter("run") if r.text == "Peak in March")
    run.text = "Peak in April"
    after = _describe_markdown(root, "demo.twbx").splitlines()
    assert [line for line in after if line not in text.splitlines()] == [
        '- annotation area: "Peak in April"'
    ]


@pytest.mark.parametrize(
    ("scope", "line"),
    [
        ("", "- grid lines: hidden"),
        (" scope='rows'", "- grid lines: horizontal hidden"),
        (" scope='cols'", "- grid lines: vertical hidden"),
    ],
    ids=["all", "rows", "cols"],
)
def test_hidden_grid_lines_follow_the_formatting_line(scope: str, line: str) -> None:
    style = (
        "<style>"
        "<style-rule element='table'>"
        "<format attr='background-color' value='#0B0D17' /></style-rule>"
        "<style-rule element='gridline'>"
        f"<format attr='stroke-size'{scope} value='0' />"
        f"<format attr='line-visibility'{scope} value='off' />"
        "</style-rule></style>"
    )
    lines = _block(_markdown(_with(("<style />", style))), "## Worksheet Sheet 1")

    at = lines.index("- formatting: background-color=#0B0D17")
    assert lines[at + 1] == line


def test_no_grid_lines_line_without_hidden_grid_lines() -> None:
    assert "grid lines" not in _markdown(sample_xml())
