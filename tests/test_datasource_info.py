"""Tests for reading what a datasource gets its data from."""

import pytest
from lxml import etree

from tableau_local_mcp.datasource_info import (
    ConnectionInfo,
    DatasourceInfo,
    _read_datasource,
    _real_connections,
    _safe_path,
    _shown_value,
)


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
    ],
)
def test_shown_value(attr: str, value: str, expected: str) -> None:
    assert _shown_value(attr, value) == expected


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

    assert info == DatasourceInfo(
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
