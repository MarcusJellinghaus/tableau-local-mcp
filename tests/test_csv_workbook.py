"""Reading a CSV file's bytes and building a workbook package from it."""

import csv
import zipfile
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.csv_workbook import (
    _build_workbook,
    _column_types,
    _extract_entry,
    _inner_name,
    _new_id,
    _package_bytes,
    _package_name,
    _read_csv,
    _separator,
    _typed_rows,
    _update_time,
)
from tableau_local_mcp.hyper_engine import _extract_bytes
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import describe_workbook, workbook
from tableau_local_mcp.twb_writer import workbook_bytes


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_separator_is_detected(sep: str) -> None:
    data = sep.join(["Order Date", "Amount", "Region"]) + "\n"
    data += sep.join(["2025-01-14", "1846.50", "North"]) + "\n"

    separator, header, rows = _read_csv("sales.csv", data.encode())

    assert separator == sep
    assert header == ["Order Date", "Amount", "Region"]
    assert rows == [["2025-01-14", "1846.50", "North"]]


def test_quoted_separator_does_not_count() -> None:
    """`"a,b";c` is two columns split by `;`, not two split by `,`."""
    assert _separator('"a,b";c\n1;2\n') == ";"


@pytest.mark.parametrize("text", ["a;b,c\n", "a|b\tc\n", "Amount\n12\n", ""])
def test_tie_or_single_column_gives_comma(text: str) -> None:
    assert _separator(text) == ","


def test_bom_is_ignored() -> None:
    plain = _read_csv("a.csv", "Größe,b\n1,2\n".encode())
    with_bom = _read_csv("a.csv", "﻿Größe,b\n1,2\n".encode())

    assert with_bom == plain
    assert plain[1] == ["Größe", "b"]


@pytest.mark.parametrize(
    "data",
    ["Größe,b\n1,2\n".encode("latin-1"), "a,b\n1,2\n".encode("utf-16")],
    ids=["latin-1", "utf-16"],
)
def test_other_encodings_are_refused(data: bytes) -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("data/a.csv", data)

    assert "'data/a.csv' is not UTF-8" in str(info.value)
    assert "save the CSV file as UTF-8" in str(info.value)


@pytest.mark.parametrize("data", [b"", b"\n1,2\n"], ids=["empty", "blank first row"])
def test_missing_header_is_refused(data: bytes) -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", data)

    assert "'a.csv'" in str(info.value)
    assert "the first row must hold the column names" in str(info.value)


def test_empty_header_name_is_refused() -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", b"Region, ,Amount\nNorth,x,12\n")

    assert "'a.csv' has an empty column name in column 2" in str(info.value)


def test_header_name_with_outer_spaces_is_refused() -> None:
    """Tool inputs strip whitespace, so ` Amount` could not be found by the other tools."""
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", b"Region, Amount\nNorth, 12\n")

    assert str(info.value) == (
        "'a.csv' has the column name ' Amount' in column 2 with spaces at the start "
        "or end: remove them from the first row"
    )


@pytest.mark.parametrize("char", ["\x00", "\x0b", "\x1f", chr(0xFFFE)])
def test_header_name_with_a_non_xml_character_is_refused(char: str) -> None:
    name = f"Am{char}ount"

    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", f"Region,{name}\nNorth,12\n".encode())

    assert str(info.value).startswith(
        f"'a.csv' has the column name {name!r} in column 2 with a character a "
        "workbook can't hold"
    )


def test_duplicate_header_names_are_refused_ignoring_case() -> None:
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", b"Amount,Region,amount\n1,North,2\n")

    assert "'a.csv' has the duplicate column names 'Amount' and 'amount'" in str(
        info.value
    )


@pytest.mark.parametrize(
    ("data", "first", "second"),
    [
        ("Size [cm],size (CM)\n1,2\n", "Size [cm]", "size (CM)"),
        # Quoted, so the tab can't be taken as the separator.
        ('"a\tb",a_b\n1,2\n', "a\tb", "a_b"),
        ('"a\r\nb",a__b\n1,2\n', "a\r\nb", "a__b"),
    ],
)
def test_names_equal_inside_tableau_are_refused(
    data: str, first: str, second: str
) -> None:
    """Tableau gives both names the same inner name, so the fields would clash."""
    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", data.encode())

    assert f"'a.csv' has the duplicate column names '{first}' and '{second}'" in str(
        info.value
    )


def test_field_size_limit_is_a_tool_failure() -> None:
    long_field = "x" * (csv.field_size_limit() + 1)

    with pytest.raises(ToolFailure) as info:
        _read_csv("a.csv", f'Name\n"{long_field}"\n'.encode())

    assert str(info.value).startswith("Could not read 'a.csv' as CSV: ")


def test_special_names_are_kept_as_given() -> None:
    data = 'Größe €;Size [cm];"a,b";"R&D \'x\' ""y"""\n1;2;3;4\n'

    _, header, _ = _read_csv("a.csv", data.encode())

    assert header == ["Größe €", "Size [cm]", "a,b", "R&D 'x' \"y\""]


def _type_of(*values: str) -> tuple[str, list[str]]:
    """The datatype of one column `c` holding these values, and the unrecognised names."""
    types, unrecognised = _column_types(["c"], [[v] for v in values])
    return types[0], unrecognised


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("1846.50", "12", "-3"), "real"),
        (("0", "0.5"), "real"),
        (("2025-01-14", "2024-02-29"), "date"),
        # A plain integer is a number, even when it reads like a date.
        (("20250114",), "real"),
    ],
)
def test_recognised_types(values: tuple[str, ...], expected: str) -> None:
    assert _type_of(*values) == (expected, [])


@pytest.mark.parametrize(
    "value",
    [
        "01234",
        "1e5",
        "nan",
        "1_000",
        "1.846,50",
        "14.01.2025",
        "2025-01-14 10:00",
        "true",
        "2025-02-30",
        "١٢",
        "٢٠٢٥-٠١-١٤",
    ],
)
def test_other_values_stay_text(value: str) -> None:
    assert _type_of("12", value)[0] == "string"
    assert _type_of("2025-01-14", value)[0] == "string"


def test_empty_cells_are_ignored() -> None:
    types, unrecognised = _column_types(
        ["Date", "Amount", "Note"],
        [["2025-01-14", "", ""], ["", "12", " "], ["2025-01-15", "3.5"]],
    )

    assert types == ["date", "real", "string"]
    assert unrecognised == []


def test_extra_cells_are_ignored() -> None:
    assert _column_types(["Amount"], [["12", "x"], ["3"]]) == (["real"], [])


@pytest.mark.parametrize(
    ("values", "named"),
    [
        (("1.846,50", "12,00"), True),
        (("14.01.2025", "15.01.2025"), True),
        # Leading zeros keep a column text on purpose, so it isn't named.
        (("01234", "80331"), False),
        (("01234", "1.846,50"), True),
        (("North", "South"), False),
        (("North", "12"), False),
        (("١٢",), False),
    ],
)
def test_unrecognised_formats_are_named(values: tuple[str, ...], named: bool) -> None:
    assert _type_of(*values) == ("string", ["c"] if named else [])


def test_types_of_read_csv() -> None:
    data = "Order Date;Amount;Price\n2025-01-14;1846.50;1.846,50\n2025-01-15;12;3,00\n"
    _, header, rows = _read_csv("a.csv", data.encode())

    assert _column_types(header, rows) == (["date", "real", "string"], ["Price"])


def test_blank_lines_are_skipped() -> None:
    _, header, rows = _read_csv("a.csv", b"a,b\n1,2\n\n3,4\n\n")

    assert header == ["a", "b"]
    assert rows == [["1", "2"], ["3", "4"]]


def test_value_too_large_for_a_number_stays_text() -> None:
    """`9` repeated 400 times becomes `inf` as a float, which the extract can't hold."""
    assert _type_of("12", "9" * 400) == ("string", [])


def test_typed_rows_give_the_values_of_each_type() -> None:
    rows = _typed_rows(
        ["date", "real", "string"],
        [["2025-01-14", "1846.50", "North"], ["2024-02-29", "-3", "x y"]],
    )

    assert rows == [
        (date(2025, 1, 14), 1846.5, "North"),
        (date(2024, 2, 29), -3.0, "x y"),
    ]
    assert isinstance(rows[1][1], float)


def test_typed_rows_empty_and_missing_cells_are_null() -> None:
    rows = _typed_rows(["date", "real", "string"], [["", "", ""], [], [""]])

    assert rows == [(None, None, None)] * 3


def test_typed_rows_cells_of_only_spaces() -> None:
    rows = _typed_rows(["date", "real", "string"], [["  ", "  ", "  "]])

    assert rows == [(None, None, "  ")]


def test_typed_rows_drop_extra_cells() -> None:
    rows = _typed_rows(["real", "string"], [["1", "a", "x", "y"], ["2"]])

    assert rows == [(1.0, "a"), (2.0, None)]
    assert all(len(row) == 2 for row in rows)


def test_typed_rows_of_no_rows() -> None:
    assert not _typed_rows(["real"], [])


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("data/Sales 2025 (v2).csv", "Sales 2025 _v2_.csv"),
        ("Größe [cm].csv", "Größe _cm_.csv"),
        ("Umsatz €.csv", "Umsatz _.csv"),
        ("a_b-c.d.csv", "a_b-c_d.csv"),
    ],
)
def test_package_name(path: str, expected: str) -> None:
    assert _package_name(path) == expected


_SALES_CSV = (
    b"Order Date,Region,Amount\n2025-01-14,North,1846.50\n2025-01-15,South,12\n"
)


def _write_package(
    path: Path,
    header: list[str],
    types: list[str],
    separator: str = ",",
    csv_data: bytes = _SALES_CSV,
) -> Path:
    """Build a package from a CSV file `sales.csv` and write it to `path`.

    The extract holds no rows; it has the columns of `header` and `types`.
    """
    counts = [0] * len(header)
    tree = _build_workbook(
        "sales", "sales.csv", header, types, separator, counts, datetime.now()
    )
    twb = workbook_bytes(tree, b"")
    hyper = _extract_bytes(path.name, [_inner_name(h) for h in header], types, [])
    path.write_bytes(
        _package_bytes(
            [
                (f"{path.stem}.twb", twb),
                ("Data/sales.csv", csv_data),
                (_extract_entry("sales.csv"), hyper),
            ]
        )
    )
    return path


def _tree(path: Path) -> etree._Element:
    with zipfile.ZipFile(path) as archive:
        return etree.fromstring(archive.read(f"{path.stem}.twb"))


def test_built_package_passes_the_check_and_lists_its_fields(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    path = _write_package(
        tmp_path / "sales.twbx",
        ["Order Date", "Region", "Amount"],
        ["date", "string", "real"],
    )

    assert check_file(path) == []
    fields = run_tool(
        workbook.tableau_list_fields, DatasourceSelector, filepath=str(path)
    )
    overview = run_tool(
        describe_workbook.tableau_describe_workbook,
        describe_workbook.DescribeWorkbookInput,
        filepath=str(path),
    )

    assert fields == (
        "sales: 3 fields\n"
        "dimensions, date (1): Order Date\n"
        "dimensions, string (1): Region\n"
        "measures, real (1): Amount"
    ), fields
    assert "\nsales (federated." in overview, overview
    assert "textscan sales.csv" in overview, overview


def test_special_names_come_back_unchanged(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
    names = ["Größe €", "Size [cm]", "a,b", "R&D 'x' \"y\""]
    path = _write_package(tmp_path / "special.twbx", names, ["real"] * 4)

    assert check_file(path) == []
    fields = run_tool(
        workbook.tableau_list_fields, DatasourceSelector, filepath=str(path)
    )

    # `Size [cm]` has a caption column, and fields with a role are listed first.
    assert fields == (
        'sales: 4 fields\nmeasures, real (4): Size [cm], Größe €, "a,b", R&D \'x\' "y"'
    ), fields
    columns = _tree(path).find("datasources/datasource/connection/relation/columns")
    assert columns is not None
    assert columns[1].get("name") == "Size (cm)"


def test_separator_is_written(tmp_path: Path) -> None:
    path = _write_package(
        tmp_path / "semi.twbx", ["Region", "Amount"], ["string", "real"], ";"
    )

    root = _tree(path)

    # The connection's relation and its copy in the object graph
    assert [c.get("separator") for c in root.iter("columns")] == [";", ";"]
    delimiter = root.find(
        ".//metadata-record[@class='capability']/attributes/"
        "attribute[@name='field-delimiter']"
    )
    assert delimiter is not None and delimiter.text == '";"'
    assert check_file(path) == []


def _ids(tree: etree._ElementTree) -> list[str | None]:
    root = tree.getroot()
    ds = root.find("datasources/datasource")
    assert ds is not None
    values = [ds.get("name")]
    values += [c.get("name") for c in ds.iter("named-connection")]
    values += [o.get("id") for o in ds.iter("object")]
    values += [s.get("uuid") for s in root.iter("simple-id")]
    return values


_CREATED = datetime(2026, 12, 24, 19, 2, 6)


def _build(
    header: list[str], types: list[str], counts: list[int]
) -> etree._ElementTree:
    """Build the tree of a workbook on `a.csv`, its extract made at `_CREATED`."""
    return _build_workbook("a", "a.csv", header, types, ",", counts, _CREATED)


def test_build_uses_inner_names_and_caption_columns() -> None:
    header = ["Size [cm]", "line\nbreak", "cr\r\nlf", "a\tb", "Region"]
    root = _build(header, ["real", "real", "real", "real", "string"], [0] * 5).getroot()

    ds = root.find("datasources/datasource")
    assert ds is not None
    columns = ds.find("connection/relation/columns")
    assert columns is not None
    assert [c.get("name") for c in columns] == [
        "Size (cm)",
        "line_break",
        "cr__lf",
        "a_b",
        "Region",
    ]
    captions = {
        c.get("caption"): c.get("name")
        for c in ds.findall("column[@caption]")
        if c.get("datatype") != "table"
    }
    assert captions == {
        "Size [cm]": "[Size (cm)]",
        "line\nbreak": "[line_break]",
        "cr\r\nlf": "[cr__lf]",
        "a\tb": "[a_b]",
    }


def test_two_builds_have_different_ids() -> None:
    first = _ids(_build_workbook("a", "a.csv", ["x"], ["real"], ",", [1], _CREATED))
    second = _ids(_build_workbook("a", "a.csv", ["x"], ["real"], ",", [1], _CREATED))

    assert len(first) == 5
    assert all(a != b for a, b in zip(first, second, strict=True))
    assert len(set(first)) == len(first)


def test_new_id_has_the_form_of_tableau_ids() -> None:
    value = _new_id()

    assert len(value) == 28
    assert value.isascii() and value.isalnum() and value == value.lower()


def test_tree_has_one_extract_and_no_thumbnails() -> None:
    root = _build_workbook("a", "a.csv", ["x"], ["real"], ",", [1], _CREATED).getroot()

    ds = root.find("datasources/datasource")
    assert ds is not None
    extracts = root.findall(".//extract")
    assert len(extracts) == 1 and extracts[0].getparent() is ds
    assert extracts[0].get("enabled") == "true"
    tags = [child.tag for child in ds]
    table = ds.find("column[@datatype='table']")
    assert table is not None
    assert ds.index(table) < tags.index("extract") < tags.index("layout")
    assert root.find(".//thumbnails") is None
    conn = extracts[0].find("connection")
    assert conn is not None
    assert conn.get("class") == "hyper"
    assert conn.get("dbname") == _extract_entry("a.csv") == "Data/Extracts/a.hyper"
    assert conn.get("update-time") == "12/24/2026 07:02:06 PM"
    relation = conn.find("relation")
    assert relation is not None and relation.get("table") == "[Extract].[Extract]"
    obj = ds.find("object-graph/objects/object")
    assert obj is not None
    assert [p.get("context") for p in obj.findall("properties")] == ["", "extract"]
    extract_relation = obj.find("properties[@context='extract']/relation")
    assert extract_relation is not None
    assert extract_relation.get("table") == "[Extract].[Extract]"
    assert extract_relation.get("name") == "Extract"


def test_extract_records_are_copies_of_the_csv_records() -> None:
    header = ["Order Date", "Region", "Amount"]
    root = _build(header, ["date", "string", "real"], [2, 3, 0]).getroot()

    csv_records = root.findall(
        "datasources/datasource/connection/metadata-records/metadata-record[@class='column']"
    )
    extract_records = root.findall(
        "datasources/datasource/extract/connection/metadata-records/metadata-record"
    )
    assert [r.findtext("remote-name") for r in extract_records] == header
    assert len(extract_records) == len(csv_records) == 3
    for csv_record, record, count in zip(
        csv_records, extract_records, ["2", "3", "0"], strict=True
    ):
        tags = [child.tag for child in record]
        assert tags[tags.index("ordinal") + 1] == "family"
        assert tags[tags.index("aggregation") + 1] == "approx-count"
        assert record.findtext("family") == "a.csv"
        assert record.findtext("approx-count") == count
        assert record.findtext("parent-name") == "[Extract]"
        expected = etree.fromstring(etree.tostring(record))
        for tag in ("family", "approx-count"):
            found = expected.find(tag)
            assert found is not None
            expected.remove(found)
        parent = expected.find("parent-name")
        assert parent is not None
        parent.text = "[a.csv]"
        assert etree.tostring(expected) == etree.tostring(csv_record)
    assert [r.find("collation") is not None for r in extract_records] == [
        False,
        True,
        False,
    ]


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 12, 24, 19, 2, 6), "12/24/2026 07:02:06 PM"),
        (datetime(2026, 1, 5, 0, 7, 9), "01/05/2026 12:07:09 AM"),
        (datetime(2026, 1, 5, 12, 0, 0), "01/05/2026 12:00:00 PM"),
    ],
    ids=["evening", "midnight", "noon"],
)
def test_update_time(moment: datetime, expected: str) -> None:
    assert _update_time(moment) == expected


def test_extract_entry() -> None:
    assert _extract_entry("Places 2025.csv") == "Data/Extracts/Places 2025.hyper"


def test_package_holds_the_workbook_and_the_csv(tmp_path: Path) -> None:
    data = "Größe\r\n1\r\n".encode()
    path = _write_package(tmp_path / "sales.twbx", ["Größe"], ["real"], csv_data=data)

    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == [
            "sales.twb",
            "Data/sales.csv",
            "Data/Extracts/sales.hyper",
        ]
        assert archive.read("Data/sales.csv") == data
