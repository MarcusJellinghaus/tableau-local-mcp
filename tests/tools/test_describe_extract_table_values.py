"""The `field`, `page` and `search` options of describe_extract_table, end to end.

With `field`, the reply shows that field's values instead of the columns; without it,
the reply stays as it is (see test_extracts.py).
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from tableauhyperapi import Connection, CreateMode, Name, TableName

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools.extracts import (
    DescribeExtractTableInput,
    describe_extract_table,
)

RunTool = Callable[..., str]
REGION_REPLY = [
    "Region: values 1-4 of 4, most rows first",
    "South",
    "West",
    "East",
    "North",
]
TWO = "Data/Extracts/two.hyper"
TWO_TABLES_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='26.3'>
  <datasources>
    <datasource caption='Shop' name='federated.shop'>
      <column caption='Town' datatype='string' name='[City]' role='dimension'/>
      <extract enabled='true'>
        <connection class='hyper' dbname='{TWO}'>
          <relation type='join'>
            <relation name='Orders' table='[Extract].[Orders]' type='table'/>
            <relation name='People' table='[Extract].[People]' type='table'/>
          </relation>
          <metadata-records>
            <metadata-record class='column'><remote-name>Region</remote-name>
              <local-name>[Region]</local-name><parent-name>[Orders]</parent-name>
            </metadata-record>
            <metadata-record class='column'><remote-name>City</remote-name>
              <local-name>[City]</local-name><parent-name>[People]</parent-name>
            </metadata-record>
          </metadata-records>
        </connection>
      </extract>
    </datasource>
  </datasources>
</workbook>
"""


def _caption(name: str, caption: str) -> tuple[str, str]:
    """The sample replacement that gives the datasource field `name` a caption."""
    column = (
        f"<column caption='{caption}' datatype='string' name='[{name}]' "
        "role='dimension' type='nominal' />"
    )
    return "<extract count", column + "<extract count"


def _describe(run_tool: RunTool, path: Path, **fields: object) -> str:
    return run_tool(
        describe_extract_table, DescribeExtractTableInput, file_path=str(path), **fields
    )


def _refusal(run_tool: RunTool, path: Path, **fields: object) -> str:
    with pytest.raises(ToolFailure) as caught:
        _describe(run_tool, path, **fields)
    return str(caught.value)


def _text_hyper(path: Path, tables: dict[str, dict[str, list[str]]]) -> Path:
    """Write tables of TEXT columns into schema "Extract"; columns of a table hold equal row counts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as conn,
    ):
        conn.execute_command('CREATE SCHEMA "Extract"')
        for table, columns in tables.items():
            target = TableName("Extract", table)
            names = ", ".join(f"{Name(c)} TEXT" for c in columns)
            conn.execute_command(f"CREATE TABLE {target} ({names})")
            for row in zip(*columns.values(), strict=True):
                cells = ", ".join("'" + v.replace("'", "''") + "'" for v in row)
                conn.execute_command(
                    f"INSERT INTO {target} VALUES ({cells})"  # noqa: S608  # test rows, written in the test
                )
    return path


@pytest.mark.parametrize("field", ["Region", "[Region]"])
def test_sample_text_field_lists_its_values(
    sample: Callable[..., Path], run_tool: RunTool, field: str
) -> None:
    assert _describe(run_tool, sample(), field_name=field).split("\n") == REGION_REPLY


def test_sample_field_by_extract_column(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample(_caption("Region", "Area"))

    reply = _describe(run_tool, path, field_name="Region").split("\n")

    assert reply == ["Area" + REGION_REPLY[0].removeprefix("Region"), *REGION_REPLY[1:]]


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("Order Date", "Order Date: 2025-01-14 to 2025-12-27, 49 different values"),
        ("Amount", "Amount: 105.49 to 1978.47, 50 different values"),
    ],
)
def test_sample_date_and_number_fields_give_a_range(
    sample: Callable[..., Path], run_tool: RunTool, field: str, expected: str
) -> None:
    assert _describe(run_tool, sample(), field_name=field) == expected


def test_renamed_field_shows_its_caption(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample(_caption("Product", "Item"))

    reply = _describe(run_tool, path, field_name="Item").split("\n")

    assert reply[0] == "Item: values 1-5 of 5, most rows first", reply
    assert sorted(reply[1:]) == ["Doohickey", "Gadget", "Gizmo", "Sprocket", "Widget"]


def test_search_and_page_reach_the_values(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample()

    assert _describe(run_tool, path, field_name="Region", search="TH").split("\n") == [
        'Region: matches 1-2 of 2 for "TH", most rows first',
        "South",
        "North",
    ]
    assert _describe(run_tool, path, field_name="Region", page=2) == (
        "Region: page 2 is past the end; 4 values, 1 page"
    )


@pytest.fixture
def two_tables(tmp_path: Path, make_twbx: Callable[..., Path]) -> Path:
    """A .twbx whose one extract holds "Orders"(Region) and "People"(City, caption Town)."""
    hyper = _text_hyper(
        tmp_path / "hypers" / "two.hyper",
        {
            "Orders": {"Region": ["East", "West", "West"]},
            "People": {"City": ["Oslo", "Rome"]},
        },
    )
    return make_twbx(
        tmp_path / "shop.twbx", {TWO: hyper.read_bytes()}, twb=TWO_TABLES_TWB
    )


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("Region", ["Region: values 1-2 of 2, most rows first", "West", "East"]),
        ("Town", ["Town: values 1-2 of 2, most rows first", "Oslo", "Rome"]),
    ],
)
def test_field_finds_its_table_in_the_extract(
    two_tables: Path, run_tool: RunTool, field: str, expected: list[str]
) -> None:
    assert _describe(run_tool, two_tables, field_name=field).split("\n") == expected


def test_without_field_several_tables_still_need_table_name(
    two_tables: Path, run_tool: RunTool
) -> None:
    assert _refusal(run_tool, two_tables).startswith(
        "Multiple tables found in schema 'Extract'. Please specify table_name."
    )


LIVE = "Data/Datasources/live.hyper"
LIVE_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='26.3'>
  <datasources>
    <datasource caption='Live' name='federated.live'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='live' name='hyper.1'>
            <connection class='hyper' dbname='{LIVE}'/>
          </named-connection>
        </named-connections>
        <relation connection='hyper.1' name='Extract' table='[Extract].[Extract]'
          type='table'/>
        <metadata-records>
          <metadata-record class='column'><remote-name>Region</remote-name>
            <local-name>[Region]</local-name><parent-name>[Extract]</parent-name>
          </metadata-record>
        </metadata-records>
      </connection>
    </datasource>
  </datasources>
</workbook>
"""


def test_live_connection_to_a_packaged_hyper_lists_values(
    tmp_path: Path, make_twbx: Callable[..., Path], run_tool: RunTool
) -> None:
    hyper = _text_hyper(
        tmp_path / "hypers" / "live.hyper",
        {"Extract": {"Region": ["East", "West", "West"]}},
    )
    path = make_twbx(tmp_path / "live.twbx", {LIVE: hyper.read_bytes()}, twb=LIVE_TWB)

    assert _describe(run_tool, path, field_name="Region").split("\n") == [
        "Region: values 1-2 of 2, most rows first",
        "West",
        "East",
    ]


@pytest.fixture
def plain_hyper(tmp_path: Path) -> Path:
    return _text_hyper(
        tmp_path / "shop.hyper",
        {"Extract": {"Region": ["East", "West", "West"], "City": ["a", "b", "c"]}},
    )


def test_plain_hyper_field_is_a_column(plain_hyper: Path, run_tool: RunTool) -> None:
    assert _describe(run_tool, plain_hyper, field_name="Region").split("\n") == [
        "Region: values 1-2 of 2, most rows first",
        "West",
        "East",
    ]


def test_plain_hyper_unknown_column_lists_the_columns(
    plain_hyper: Path, run_tool: RunTool
) -> None:
    assert _refusal(run_tool, plain_hyper, field_name="Sales") == (
        'No column \'Sales\' in table "Extract"."Extract". Available: Region, City'
    )


def test_plain_hyper_several_tables_keep_the_refusal(
    tmp_path: Path, run_tool: RunTool
) -> None:
    path = _text_hyper(
        tmp_path / "two.hyper", {"Orders": {"Region": ["East"]}, "People": {"City": []}}
    )

    message = _refusal(run_tool, path, field_name="Region")

    assert message.startswith("Multiple tables found in schema 'Extract'."), message
    assert _describe(run_tool, path, field_name="Region", table_name="Orders").split(
        "\n"
    ) == ["Region: values 1-1 of 1, most rows first", "East"]


def test_unknown_field_lists_the_available_fields(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    message = _refusal(run_tool, sample(), field_name="Profit")

    assert message.startswith("No field 'Profit' in extract "), message
    assert message.endswith("Available: Order Date, Region, Product, Amount"), message


@pytest.mark.parametrize("fixture", ["twb_path", "twbx_path"])
def test_workbook_without_extract_keeps_its_message(
    fixture: str, request: pytest.FixtureRequest, run_tool: RunTool
) -> None:
    path: Path = request.getfixturevalue(fixture)

    assert _refusal(run_tool, path, field_name="Region") == _refusal(run_tool, path)


@pytest.mark.parametrize("option", [{"page": 2}, {"search": "east"}])
def test_page_and_search_need_field(
    sample: Callable[..., Path], run_tool: RunTool, option: dict[str, object]
) -> None:
    with pytest.raises(ValidationError, match="need field"):
        _describe(run_tool, sample(), **option)


def test_page_1_without_field_is_the_usual_reply(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample()

    assert _describe(run_tool, path, page=1) == _describe(run_tool, path)


def test_search_of_only_spaces_is_refused(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    with pytest.raises(ValidationError, match="search"):
        _describe(run_tool, sample(), field_name="Region", search="   ")


def test_unsaved_calculated_field_is_not_stored(
    sample: Callable[..., Path], run_tool: RunTool
) -> None:
    path = sample()
    run_tool(
        cf.add_calculated_field,
        cf.AddCalculatedFieldInput,
        file_path=str(path),
        field_name="Double",
        formula="[Amount] * 2",
    )

    message = _refusal(run_tool, path, field_name="Double")

    assert message.startswith("'Double' is a calculated field, bin, group or set"), (
        message
    )
