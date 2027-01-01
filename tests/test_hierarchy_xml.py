"""Tests for the readers of a datasource's hierarchies."""

from lxml import etree

from tableau_local_mcp.hierarchy_xml import (
    _hierarchies,
    _hierarchy_fields,
    _hierarchy_of,
    _hierarchy_text,
)

_DS = etree.fromstring(
    "<datasource name='x'><drill-paths>"
    "<drill-path name='Geo'><field>[Region]</field><field>\n  [Size [cm]]]\n</field>"
    "</drill-path>"
    "<drill-path name='A'><field>[Product]</field></drill-path>"
    "</drill-paths></datasource>"
)


def test_hierarchies_in_file_order() -> None:
    assert [path.get("name") for path in _hierarchies(_DS)] == ["Geo", "A"]
    assert _hierarchies(etree.fromstring("<datasource />")) == []


def test_hierarchy_fields_are_the_stored_names_in_order() -> None:
    assert _hierarchy_fields(_hierarchies(_DS)[0]) == ["[Region]", "[Size [cm]]]"]


def test_hierarchy_of_a_field() -> None:
    assert _hierarchy_of(_DS, "[Product]") is _hierarchies(_DS)[1]
    assert _hierarchy_of(_DS, "[Amount]") is None


def test_hierarchy_text_names_fields_by_label() -> None:
    labels = {"Size [cm]": "Size"}

    assert _hierarchy_text(_hierarchies(_DS)[0], labels) == "Geo (Region > Size)"
