"""Tests for reading what a datasource gets its data from."""

import pytest
from lxml import etree

from tableau_local_mcp.data_source_info import (
    ConnectionInfo,
    DataSourceInfo,
    _connection_label,
    _read_datasource,
    _real_connections,
    _safe_path,
    _shown_link,
    _shown_value,
)


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://x/?region=<Region>", "https://x/?region=<Region>"),
        ("HTTP://x/page", "HTTP://x/page"),
        ("https://x/?region=East&token=abc", ""),
        ("https://x/?password=abc", ""),
        ("https://x/?sig=abc", ""),
        ("https://user@x/page", ""),
        ("C:\\Users\\a\\logo.png", "logo.png"),
        ("file:///C:/Users/a/logo.png", "logo.png"),
        ("Image/logo.png", "Image/logo.png"),
    ],
)
def test_shown_link(link: str, expected: str) -> None:
    assert _shown_link(link) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("demo.csv", "demo.csv"),
        ("Data/Extracts/demo.hyper", "Data/Extracts/demo.hyper"),
        ("C:\\Users\\marker\\demo.csv", "demo.csv"),
        ("/home/marker/demo.csv", "demo.csv"),
        ("\\\\server\\marker\\demo.csv", "demo.csv"),
        ("file://host/marker/demo.csv", "demo.csv"),
        ("C:\\Users\\marker\\", ""),
        ("db.example.com", "db.example.com"),
    ],
)
def test_safe_path(value: str, expected: str) -> None:
    assert _safe_path(value) == expected


# Value and expected result, the same for each path attribute.
_PATH_ATTR_CASES = [
    ("postgresql://user:SECRET@host/db", "db"),
    ("postgresql://user:SECRET@host", "host"),
    ("postgresql://host/db?user=u&password=SECRET", ""),
    ("jdbc:sqlserver://host:1433;databaseName=db;password=SECRET", ""),
    ("Server=host;Database=db;Pwd=SECRET", ""),
    ("user:SECRET@host", ""),
    ("https://host/f.csv?sv=1&sig=SECRET", ""),
    ("AccountName=x;AccountKey=SECRET", ""),
    ("postgresql://user:SEC/RET@host", "host"),
    ("postgresql://user:SE@CRET@host/db", "db"),
    ("postgresql://user:SE;CRET@host/db", "db"),
    ("postgresql://user:SE?CRET@host/db", ""),
    ("postgresql://host/db?password=SEC/RET", ""),
    ("Server=h;Pwd=SE;CRET", ""),
    ("user:SEC/RET@host", ""),
    ("PASSWORD = SECRET", ""),
    ("User Id=me", ""),
    ("uid =me", ""),
    ("Server=h;client_secret=SECRET", ""),
    ("Server=h;db_password=SECRET", ""),
    ("Server=h;ClientSecret=SECRET", ""),
    ("AccessToken=SECRET", ""),
    ("Server=h;SessionToken=SECRET", ""),
    ("Server=h;ProxyPassword=SECRET", ""),
]

# Value and expected result, the same for each attribute that is not a path.
_OTHER_ATTR_CASES = [
    ("postgresql://user:SECRET@host/db", "host/db"),
    ("postgresql://user:SECRET@host", "host"),
    ("Server=host;Database=db;Pwd=SECRET", ""),
    ("user:SECRET@host", ""),
]


@pytest.mark.parametrize(
    ("attr", "value", "expected"),
    [
        ("username", "marker", ""),
        ("username", "", ""),
        ("filename", "C:\\Users\\marker\\demo.csv", "demo.csv"),
        ("dbname", "/home/marker/demo.db", "demo.db"),
        ("server", "\\\\host\\marker\\demo.mdb", "demo.mdb"),
        ("port", "5432", "5432"),
        ("filename", "Data/demo.csv", "Data/demo.csv"),
    ]
    + [
        (attr, value, expected)
        for attr in ("server", "dbname", "filename")
        for value, expected in _PATH_ATTR_CASES
    ]
    + [
        (attr, value, expected)
        for attr in ("caption", "site", "port", "server-ds-friendly-name")
        for value, expected in _OTHER_ATTR_CASES
    ]
    + [
        # An "@" hides the value, except in a file name or caption without a ":"
        # before it; there a "user/SECRET@orcl" is still shown, an accepted limit.
        ("server", "admin@host", ""),
        ("dbname", "user/SECRET@orcl", ""),
        ("port", "u@5432", ""),
        ("filename", "a:SECRET@host", ""),
        ("filename", "report@2024.csv", "report@2024.csv"),
        ("filename", "Data/me@corp.com/x.csv", "Data/me@corp.com/x.csv"),
        ("filename", "C:\\Users\\me@corp\\x.csv", "x.csv"),
        ("caption", "me@corp.com", "me@corp.com"),
        # Plain values are shown.
        ("filename", "sales=2024.csv", "sales=2024.csv"),
        ("filename", "a;b.csv", "a;b.csv"),
        ("dbname", "a;b.csv", "a;b.csv"),
        ("filename", "design=2.csv", "design=2.csv"),
        ("filename", "guid=1.csv", "guid=1.csv"),
        ("server", "tcp:host,1433", "tcp:host,1433"),
        ("server", "[::1]", "[::1]"),
        ("server", "project:region:instance", "project:region:instance"),
        ("server", "db.example.com", "db.example.com"),
        ("dbname", "postgresql://host/db?sslmode=require", "db"),
    ],
)
def test_shown_value(attr: str, value: str, expected: str) -> None:
    assert _shown_value(attr, value) == expected


@pytest.mark.parametrize(
    ("xml", "expected"),
    [
        (
            "<named-connection caption='postgresql://user:SECRET@host/db' "
            "name='pg.1'/>",
            "host/db",
        ),
        ("<named-connection caption='Server=h;Pwd=SECRET' name='pg.1'/>", "pg.1"),
        ("<named-connection name='pg.1'/>", "pg.1"),
        ("<named-connection caption='Orders' name='pg.1'/>", "Orders"),
    ],
)
def test_connection_label(xml: str, expected: str) -> None:
    assert _connection_label(etree.fromstring(xml)) == expected


def _ds(inner: str) -> etree._Element:
    return etree.fromstring(f"<datasource name='ds'>{inner}</datasource>")


def test_real_connections_of_a_federated_datasource_are_its_named_connections() -> None:
    ds = _ds(
        "<connection class='federated'><named-connections>"
        "<named-connection name='a'><connection class='textscan' filename='a.csv'/>"
        "</named-connection>"
        "<named-connection name='b'><connection class='postgres' server='db'/>"
        "</named-connection>"
        "</named-connections></connection>"
    )

    real = _real_connections(ds)

    assert [c.get("class") for c in real] == ["textscan", "postgres"]


def test_real_connections_of_a_direct_connection_is_that_connection() -> None:
    ds = _ds("<connection class='sqlproxy' server='localhost'/>")

    assert _real_connections(ds) == [ds.find("connection")]


def test_real_connections_without_a_connection_is_empty() -> None:
    assert _real_connections(_ds("")) == []


def test_real_connections_of_a_bare_federated_connection_is_empty() -> None:
    assert _real_connections(_ds("<connection class='federated'/>")) == []


def test_real_connections_ignore_the_extract_connection() -> None:
    ds = _ds("<extract><connection class='hyper'/></extract>")

    assert _real_connections(ds) == []


def test_read_datasource() -> None:
    ds = etree.fromstring(
        "<datasource caption='Sales' name='federated.x'>"
        "<connection class='federated'><named-connections>"
        "<named-connection name='a'><connection class='textscan' username='marker' "
        "filename='C:\\Users\\marker\\a.csv'/></named-connection>"
        "</named-connections></connection>"
        "<column name='[Amount]'/>"
        "<column name='[Double]'><calculation class='tableau' formula='[Amount]*2'/>"
        "</column>"
        "<column name='[Amount (bin)]'><calculation class='bin' formula='[Amount]' "
        "size-parameter='[Parameters].[Parameter 1]'/></column>"
        "<extract enabled='0'><connection class='hyper' dbname='x.hyper'/></extract>"
        "</datasource>"
    )

    info = _read_datasource(ds)

    assert info == DataSourceInfo(
        name="federated.x",
        caption="Sales",
        connections=(ConnectionInfo(cls="textscan", filename="a.csv"),),
        extract=False,
        calculated_fields=2,
    )


@pytest.mark.parametrize(
    ("conn", "kind"),
    [
        (ConnectionInfo(cls="sqlproxy", server="tableau", dbname="Sales"), "published"),
        (ConnectionInfo(cls="textscan", filename="a.csv"), "file"),
        (ConnectionInfo(cls="postgres", server="db"), "database"),
        (ConnectionInfo(cls="hyper", dbname="x.hyper"), "database"),
        (ConnectionInfo(cls="genericodbc"), "other"),
    ],
)
def test_connection_kind(conn: ConnectionInfo, kind: str) -> None:
    assert conn.kind == kind
