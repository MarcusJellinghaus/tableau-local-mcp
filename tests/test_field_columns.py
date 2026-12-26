"""Tests for a datasource's fields, their labels, and the column the field property tools write on."""

from lxml import etree

from tableau_local_mcp.field_columns import (
    _datasource_fields,
    _editable_column,
    _field_labels,
)

_DS = (
    "<datasource name='d'>"
    "<connection class='textscan'><relation><columns>"
    "<column datatype='real' name='Amount' ordinal='0'/>"
    "<column datatype='string' name='Region' ordinal='1'/>"
    "</columns></relation></connection>"
    "<column caption='Region' datatype='string' name='[Region]' role='dimension'"
    " type='nominal'/>"
    "<column-instance column='[Region]' derivation='None' name='[none:Region:nk]'"
    " pivot='key' type='nominal'/>"
    "</datasource>"
)


def _direct(ds: etree._Element, name: str) -> list[etree._Element]:
    return [c for c in ds.findall("column") if c.get("name") == name]


def _attrib(elem: etree._Element) -> dict[str, str]:
    return {str(k): str(v) for k, v in elem.attrib.items()}


def test_editable_column_unknown_field_is_none() -> None:
    ds = etree.fromstring(_DS)
    before = etree.tostring(ds)

    assert _editable_column(ds, "Nope") is None
    assert etree.tostring(ds) == before


def test_editable_column_returns_own_column_unchanged() -> None:
    ds = etree.fromstring(_DS)
    direct = ds.find("column")
    assert direct is not None
    attrib = _attrib(direct)

    col = _editable_column(ds, "Region")

    assert col is direct
    assert _attrib(col) == attrib
    assert len(_direct(ds, "[Region]")) == 1


def test_editable_column_creates_one_column_for_raw_field() -> None:
    ds = etree.fromstring(_DS)
    connection = ds.find("connection")
    assert connection is not None
    connection_before = etree.tostring(connection)

    new = _editable_column(ds, "Amount")

    assert new is not None
    assert new.getparent() is ds
    assert _direct(ds, "[Amount]") == [new]
    assert _attrib(new) == {
        "datatype": "real",
        "name": "[Amount]",
        "role": "measure",
        "type": "quantitative",
    }
    instance = ds.find("column-instance")
    assert instance is not None
    assert ds.index(new) == ds.index(instance) - 1
    assert etree.tostring(connection) == connection_before


def test_datasource_fields_prefers_own_column_and_keeps_raw_ones() -> None:
    fields = _datasource_fields(etree.fromstring(_DS))

    assert list(fields) == ["Region", "Amount"]
    assert fields["Region"].get("caption") == "Region"
    assert fields["Amount"].get("role") == "measure"


def test_field_labels_tell_equal_captions_apart() -> None:
    ds = etree.fromstring(
        "<datasource name='d'>"
        "<column caption='Profit' datatype='real' name='[Profit]' role='measure'/>"
        "<column caption='Profit' datatype='real' name='[Calculation_1]' role='measure'>"
        "<calculation class='tableau' formula='1'/></column>"
        "<column caption='Region' datatype='string' name='[Region]' role='dimension'/>"
        "<column datatype='string' name='[Segment]' role='dimension'/>"
        "</datasource>"
    )

    labels = _field_labels(_datasource_fields(ds))

    assert labels == {
        "Profit": "Profit [Profit]",
        "Calculation_1": "Profit [Calculation_1]",
        "Region": "Region",
        "Segment": "Segment",
    }
