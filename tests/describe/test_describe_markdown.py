"""The Markdown of the command describe: sections, order, secrets and stable output."""

import asyncio
import difflib
import io
import shutil
from pathlib import Path

import pytest
from check_samples import SAMPLE, replace_once, sample_xml
from lxml import etree
from set_samples import set_group, union_filter

from tableau_local_mcp.describe.command import run
from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    tableau_add_calculated_field,
)
from tableau_local_mcp.tools.workbook import SaveWorkbookInput, tableau_save_workbook
from tableau_local_mcp.twb_writer import xml_parser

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
        tableau_add_calculated_field(
            AddCalculatedFieldInput(
                filepath=str(path), field_name=name, formula=formula
            )
        )
    )
    assert reply.startswith("Added"), reply
    saved = asyncio.run(
        tableau_save_workbook(
            SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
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
        "- East Coast: manual",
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
