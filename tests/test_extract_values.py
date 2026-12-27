"""Finding a field's column in the extract, from the workbook XML only."""

import re
import zipfile
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import TableName

from tableau_local_mcp.extract_values import (
    ExtractColumn,
    _extract_column,
    _extract_columns,
)

SAMPLE = Path(__file__).parent / "sample_workbooks" / "basic" / "demo.twbx"
ENTRY = "Data/Extracts/sales.hyper"
EXTRACT = TableName("Extract", "Extract")


def _sample_root() -> etree._Element:
    with zipfile.ZipFile(SAMPLE) as archive:
        return etree.fromstring(archive.read("demo.twb"))


def _sample_entry(root: etree._Element) -> str:
    conn = root.find(".//extract/connection[@class='hyper']")
    assert conn is not None
    return conn.get("dbname", "")


def _record(local: str, remote: str, parent: str = "[Extract]") -> str:
    return (
        "<metadata-record class='column'>"
        f"<remote-name>{remote}</remote-name><local-name>{local}</local-name>"
        f"<parent-name>{parent}</parent-name></metadata-record>"
    )


def _datasource(
    records: str,
    columns: str = "",
    *,
    name: str = "federated.sales",
    caption: str = "Sales",
    dbname: str = ENTRY,
    relations: str = "<relation name='Extract' table='[Extract].[Extract]' type='table'/>",
) -> str:
    return (
        f"<datasource name='{name}' caption='{caption}'>"
        "<connection class='federated'><relation name='sales.csv' table='[sales#csv]'"
        " type='table'/><metadata-records>"
        + _record("[Region]", "Region", "[sales.csv]")
        + "</metadata-records></connection>"
        + columns
        + f"<extract enabled='true'><connection class='hyper' dbname='{dbname}'>"
        + relations
        + f"<metadata-records>{records}</metadata-records></connection></extract>"
        "</datasource>"
    )


_PARAMS = (
    "<datasource name='Parameters' hasconnection='false' inline='true'>"
    "<column caption='Top N' datatype='integer' name='[Parameter 1]'"
    " param-domain-type='range' role='measure' type='quantitative' value='5'>"
    "<calculation class='tableau' formula='5'/></column></datasource>"
)

_SALES_RECORDS = (
    _record("[Region]", "Region")
    + _record("[Product]", "Product")
    + _record("[Amount]", "Amount")
)


def _workbook(*datasources: str) -> etree._Element:
    return etree.fromstring(
        "<workbook><datasources>" + "".join(datasources) + "</datasources></workbook>"
    )


def _refusal(root: etree._Element, field: str, table_name: str | None = None) -> str:
    with pytest.raises(ToolFailure) as caught:
        _extract_column(root, ENTRY, field, table_name)
    return str(caught.value)


@pytest.mark.parametrize("field", ["Region", "[Region]"])
def test_sample_field_finds_its_extract_column(field: str) -> None:
    root = _sample_root()

    found = _extract_column(root, _sample_entry(root), field, None)

    assert found == ExtractColumn("Region", EXTRACT, "Region")
    assert str(found.table) == '"Extract"."Extract"'


def test_sample_reads_only_the_hyper_connection_records() -> None:
    root = _sample_root()
    ds = root.find("./datasources/datasource")
    assert ds is not None

    columns = _extract_columns(ds, _sample_entry(root))

    assert columns == {
        "[Order Date]": (EXTRACT, "Order Date"),
        "[Region]": (EXTRACT, "Region"),
        "[Product]": (EXTRACT, "Product"),
        "[Amount]": (EXTRACT, "Amount"),
    }


@pytest.mark.parametrize("field", ["Item", "Product", "[Product]"])
def test_renamed_field_is_found_by_caption_and_by_column(field: str) -> None:
    columns = (
        "<column caption='Item' datatype='string' name='[Product]' role='dimension'/>"
    )
    root = _workbook(_datasource(_SALES_RECORDS, columns))

    assert _extract_column(root, ENTRY, field, None) == ExtractColumn(
        "Item", EXTRACT, "Product"
    )


def test_local_name_differing_from_remote_name() -> None:
    root = _workbook(_datasource(_record("[ID (People)]", "ID")))

    assert _extract_column(root, ENTRY, "ID (People)", None) == ExtractColumn(
        "ID (People)", EXTRACT, "ID"
    )


_TWO_TABLES = (
    "<relation type='collection'>"
    "<relation name='Orders' table='[Extract].[Orders]' type='table'/>"
    "<relation name='People' table='[Extract].[People]' type='table'/>"
    "</relation>"
)
_TWO_TABLE_RECORDS = (
    _record("[Order ID]", "Order ID", "[Orders]")
    + _record("[ID]", "ID", "[Orders]")
    + _record("[Person]", "Person", "[People]")
    + _record("[ID (People)]", "ID", "[People]")
)


def _two_tables() -> etree._Element:
    return _workbook(_datasource(_TWO_TABLE_RECORDS, relations=_TWO_TABLES))


def test_two_tables_each_field_finds_its_table() -> None:
    root = _two_tables()

    assert _extract_column(root, ENTRY, "Order ID", None) == ExtractColumn(
        "Order ID", TableName("Extract", "Orders"), "Order ID"
    )
    assert _extract_column(root, ENTRY, "Person", None) == ExtractColumn(
        "Person", TableName("Extract", "People"), "Person"
    )
    assert _extract_column(root, ENTRY, "ID (People)", None) == ExtractColumn(
        "ID (People)", TableName("Extract", "People"), "ID"
    )


def test_table_name_narrows_a_column_both_tables_have() -> None:
    root = _two_tables()

    assert _extract_column(root, ENTRY, "ID", "People") == ExtractColumn(
        "ID (People)", TableName("Extract", "People"), "ID"
    )
    assert _extract_column(root, ENTRY, "ID", "Orders") == ExtractColumn(
        "ID", TableName("Extract", "Orders"), "ID"
    )


def test_table_name_without_the_field_names_its_tables() -> None:
    root = _two_tables()

    assert _refusal(root, "Person", "Orders") == (
        "'Person' is not in table 'Orders' of the extract; tables with it: People."
    )


def _live_datasource() -> str:
    """A datasource with a live federated connection to the packaged .hyper ``ENTRY``.

    The federated connection also joins a CSV named connection, whose record is not a
    column of the .hyper.
    """
    return (
        "<datasource name='federated.live' caption='Live'>"
        "<connection class='federated'><named-connections>"
        "<named-connection caption='sales' name='hyper.1'>"
        f"<connection class='hyper' dbname='{ENTRY}'/></named-connection>"
        "<named-connection caption='notes' name='textscan.1'>"
        "<connection class='textscan' filename='notes.csv'/></named-connection>"
        "</named-connections><relation join='inner' type='join'>"
        "<relation connection='hyper.1' name='Extract' table='[Extract].[Extract]'"
        " type='table'/>"
        "<relation connection='textscan.1' name='notes.csv' table='[notes#csv]'"
        " type='table'/></relation><metadata-records>"
        + _SALES_RECORDS
        + _record("[Note]", "Note", "[notes.csv]")
        + "</metadata-records></connection></datasource>"
    )


def test_live_connection_to_a_packaged_hyper_finds_its_columns() -> None:
    root = _workbook(_live_datasource())

    assert _extract_column(root, ENTRY, "Region", None) == ExtractColumn(
        "Region", EXTRACT, "Region"
    )
    assert _refusal(root, "Note").startswith("No field 'Note' in extract")


def test_dbname_with_backslashes_matches_the_entry() -> None:
    dbname = ENTRY.replace("/", "\\")
    root = _workbook(_datasource(_SALES_RECORDS, dbname=dbname))

    assert _extract_column(root, ENTRY, "Amount", None) == ExtractColumn(
        "Amount", EXTRACT, "Amount"
    )


_NOT_STORED = {
    "calculated field": (
        "<column caption='Margin' datatype='real' name='[Calculation_1]'"
        " role='measure' type='quantitative'>"
        "<calculation class='tableau' formula='[Amount] * 2'/></column>"
    ),
    "bin": (
        "<column caption='Margin' datatype='integer' name='[Amount (bin)]'"
        " role='dimension' type='ordinal'>"
        "<calculation class='bin' decimals='0' formula='[Amount]' peg='0'"
        " size='10'/></column>"
    ),
    "group": (
        "<column caption='Margin' datatype='string' name='[Region (group)]'"
        " role='dimension' type='nominal'>"
        "<calculation class='categorical-bin' column='[Region]' new-bin='true'/>"
        "</column>"
    ),
    "set": (
        "<group caption='Margin' name='[Region Set]' name-style='unqualified'>"
        "<groupfilter function='member' level='[Region]' member='&quot;East&quot;'/>"
        "</group>"
    ),
}


@pytest.mark.parametrize("kind", list(_NOT_STORED))
def test_field_not_stored_in_the_extract_is_refused(kind: str) -> None:
    root = _workbook(_datasource(_SALES_RECORDS, _NOT_STORED[kind]))

    assert _refusal(root, "Margin") == (
        "'Margin' is a calculated field, bin, group or set: its values aren't stored"
        " in the extract. See tableau_list_calculated_fields."
    )


def test_parameter_is_refused() -> None:
    root = _workbook(_PARAMS, _datasource(_SALES_RECORDS))

    assert _refusal(root, "Top N") == (
        "'Top N' is a parameter, not a field of the extract. See tableau_list_parameters."
    )


def test_unknown_field_lists_the_available_captions() -> None:
    columns = (
        "<column caption='Item' datatype='string' name='[Product]' role='dimension'/>"
    )
    root = _workbook(_PARAMS, _datasource(_SALES_RECORDS, columns))

    assert _refusal(root, "Colour") == (
        f"No field 'Colour' in extract '{ENTRY}'. Available: Item, Region, Amount"
    )


def test_fields_of_other_extracts_count_as_unknown() -> None:
    other = _datasource(
        _record("[Colour]", "Colour"), name="federated.other", dbname="Data/other.hyper"
    )
    root = _workbook(_datasource(_SALES_RECORDS), other)

    assert _refusal(root, "Colour").startswith("No field 'Colour' in extract")


def test_same_caption_in_two_datasources_lists_the_columns() -> None:
    first = _datasource(
        _SALES_RECORDS,
        "<column caption='Item' datatype='string' name='[Product]' role='dimension'/>",
    )
    second = _datasource(
        _record("[Name]", "Name"),
        "<column caption='Item' datatype='string' name='[Name]' role='dimension'/>",
        name="federated.copy",
        caption="Copy",
    )
    root = _workbook(first, second)

    assert _refusal(root, "Item") == (
        "'Item' names several columns of the extract; pass one of them as field:"
        " Name, Product"
    )


def test_same_column_in_two_datasources_resolves() -> None:
    second = _datasource(_SALES_RECORDS, name="federated.copy", caption="Copy")
    root = _workbook(_datasource(_SALES_RECORDS), second)

    assert _extract_column(root, ENTRY, "Region", None) == ExtractColumn(
        "Region", EXTRACT, "Region"
    )


def test_no_datasource_uses_the_extract() -> None:
    root = _workbook(_PARAMS, _datasource(_SALES_RECORDS, dbname="Data/other.hyper"))

    assert _refusal(root, "Region") == (
        f"No datasource of the workbook uses extract '{ENTRY}'; its fields can't be"
        " found."
    )


def test_same_name_refusal_round_trip() -> None:
    root = _two_tables()

    message = _refusal(root, "ID")

    assert message == (
        "'ID' names several columns of the extract; pass one of them as field:"
        " ID (tables Orders, People); for those, pass table_name too"
    )
    listed = message.split("field: ", 1)[1].split("; for those", 1)[0]
    resolved = set()
    for match in re.finditer(r"([^,]+?)(?: \(tables ([^)]*)\))?(?:, |$)", listed):
        column, tables = match.group(1), match.group(2)
        for table in tables.split(", ") if tables else [None]:
            found = _extract_column(root, ENTRY, column, table)
            assert found.column == column
            resolved.add(found)
    assert resolved == {
        ExtractColumn("ID", TableName("Extract", "Orders"), "ID"),
        ExtractColumn("ID (People)", TableName("Extract", "People"), "ID"),
    }


def test_same_name_refusal_round_trip_with_bare_columns() -> None:
    first = _datasource(
        _SALES_RECORDS,
        "<column caption='Item' datatype='string' name='[Product]' role='dimension'/>",
    )
    second = _datasource(
        _record("[Name]", "Name"),
        "<column caption='Item' datatype='string' name='[Name]' role='dimension'/>",
        name="federated.copy",
        caption="Copy",
    )
    root = _workbook(first, second)

    listed = _refusal(root, "Item").split("field: ", 1)[1].split(", ")

    assert [_extract_column(root, ENTRY, c, None).column for c in listed] == listed


def test_record_without_relation_refuses_only_its_field() -> None:
    records = _SALES_RECORDS + _record("[Lost]", "Lost", "[Gone]")
    root = _workbook(_datasource(records))

    assert _refusal(root, "Lost") == (
        "'Lost': the extract doesn't say which table holds its column 'Lost'."
    )
    assert _extract_column(root, ENTRY, "Region", None) == ExtractColumn(
        "Region", EXTRACT, "Region"
    )
