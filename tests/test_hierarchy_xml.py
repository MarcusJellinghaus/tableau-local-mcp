"""Tests for reading and writing a datasource's hierarchies."""

from lxml import etree

from tableau_local_mcp.hierarchy_xml import (
    _find_hierarchy,
    _hierarchies,
    _hierarchy_fields,
    _hierarchy_of,
    _hierarchy_text,
    _new_hierarchy,
    _remove_hierarchy,
    _set_hierarchy_fields,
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


def _ds(inner: str = "") -> etree._Element:
    return etree.fromstring(f"<datasource name='x'>{inner}</datasource>")


def test_find_hierarchy_prefers_the_exact_name() -> None:
    ds = _ds(
        "<drill-paths><drill-path name='Geo' /><drill-path name='geo' /></drill-paths>"
    )
    upper, lower = _hierarchies(ds)

    assert _find_hierarchy(ds, "geo") is lower
    assert _find_hierarchy(ds, "GEO") is upper
    assert _find_hierarchy(ds, "Nope") is None


def test_new_hierarchy_goes_to_its_place_in_the_datasource() -> None:
    ds = _ds("<column name='[A]' /><layout />")

    _new_hierarchy(ds, "One")
    _new_hierarchy(ds, "Two")

    assert [child.tag for child in ds] == ["column", "drill-paths", "layout"]
    assert [path.get("name") for path in _hierarchies(ds)] == ["One", "Two"]


def test_set_hierarchy_fields_replaces_them_before_the_description() -> None:
    ds = _ds(
        "<drill-paths><drill-path name='Geo'><field>[Old]</field><desc />"
        "</drill-path></drill-paths>"
    )
    path = _hierarchies(ds)[0]

    _set_hierarchy_fields(path, ["[A]", "[B]"])

    assert _hierarchy_fields(path) == ["[A]", "[B]"]
    assert [child.tag for child in path] == ["field", "field", "desc"]


def test_remove_hierarchy_takes_its_folder_item_and_the_empty_drill_paths() -> None:
    ds = _ds(
        "<drill-paths><drill-path name='A]' /><drill-path name='B' /></drill-paths>"
        "<folders-common><folder name='F'>"
        "<folder-item name='[A]]]' type='drillpath' />"
        "<folder-item name='[B]' type='field' />"
        "</folder></folders-common>"
    )
    first, second = _hierarchies(ds)

    _remove_hierarchy(ds, first)

    assert [path.get("name") for path in _hierarchies(ds)] == ["B"]
    assert len(ds.findall("folders-common/folder/folder-item")) == 1

    _remove_hierarchy(ds, second)

    assert ds.find("drill-paths") is None
    # The field of the same name keeps its folder entry
    assert len(ds.findall("folders-common/folder/folder-item[@type='field']")) == 1
