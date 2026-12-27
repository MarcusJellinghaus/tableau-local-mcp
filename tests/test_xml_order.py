"""Tests for the child element order, manifest and simple-id helpers, and zone kinds."""

import re

import pytest
from lxml import etree

from tableau_local_mcp.xml_order import (
    _SHEET_IDS,
    _VIEW_PRECEDING,
    _ZONE_KINDS,
    _add_manifest_entry,
    _add_simple_id,
    _declare_marks,
    _insert_after_last,
    _manifest_has,
    _new_uuid,
    _zone_kind,
)

_MANIFEST = "document-format-change-manifest"


@pytest.mark.parametrize(
    ("attrib", "kind"),
    [
        *(({"type-v2": raw}, word) for raw, word in _ZONE_KINDS.items()),
        *(({"type-v2": raw}, raw) for raw in ("filter", "title", "text", "web")),
        ({"type-v2": "layout-flow", "param": "vert"}, "vert"),
        ({"type-v2": "layout-flow", "param": "horz"}, "horz"),
        ({"type-v2": "layout-flow"}, "layout-flow"),
        ({"name": "Sheet 1"}, "worksheet"),
        ({}, "?"),
        ({"type": "filter", "name": "Sheet 1"}, "filter"),
        ({"_.fcp.SetMembershipControl.true...type-v2": "filter"}, "filter"),
        ({"type-v2": "title", "type": "filter"}, "title"),
        ({"type-v2": "highlighter"}, "highlighter"),
    ],
)
def test_zone_kind(attrib: dict[str, str], kind: str) -> None:
    assert _zone_kind(etree.Element("zone", attrib)) == kind


def test_insert_after_last_goes_after_preceding_tags() -> None:
    view = etree.fromstring(
        "<view><datasources/><datasource-dependencies/><filter/><aggregation/></view>"
    )
    new = etree.Element("filter")
    assert _insert_after_last(view, new, _VIEW_PRECEDING) is new
    assert view.index(new) == 3
    assert [c.tag for c in view] == [
        "datasources",
        "datasource-dependencies",
        "filter",
        "filter",
        "aggregation",
    ]


@pytest.mark.parametrize(
    ("xml", "declared"),
    [
        (f"<workbook><{_MANIFEST}><SortTagCleanup /></{_MANIFEST}></workbook>", True),
        (
            f"<workbook><{_MANIFEST}><_.fcp.X.true...SortTagCleanup /></{_MANIFEST}>"
            "</workbook>",
            True,
        ),
        (
            f"<workbook><{_MANIFEST}><_.fcp.X.false...SortTagCleanup /></{_MANIFEST}>"
            "</workbook>",
            False,
        ),
        (
            f"<workbook><{_MANIFEST}><ManifestByVersion /></{_MANIFEST}></workbook>",
            True,
        ),
        (
            f"<workbook><{_MANIFEST}><_.fcp.X.true...ManifestByVersion /></{_MANIFEST}>"
            "</workbook>",
            True,
        ),
        (f"<workbook><{_MANIFEST}><Other /></{_MANIFEST}></workbook>", False),
        ("<workbook />", False),
        (
            f"<workbook><x><{_MANIFEST}><SortTagCleanup /></{_MANIFEST}></x></workbook>",
            False,
        ),
    ],
)
def test_manifest_has(xml: str, declared: bool) -> None:
    assert _manifest_has(etree.fromstring(xml), "SortTagCleanup") is declared


def test_add_manifest_entry_keeps_true_prefixed_entry() -> None:
    xml = (
        f"<workbook><{_MANIFEST}><_.fcp.X.true...SortTagCleanup /></{_MANIFEST}>"
        "</workbook>"
    )
    root = etree.fromstring(xml)
    before = etree.tostring(root)
    _add_manifest_entry(root, "SortTagCleanup")
    assert etree.tostring(root) == before


def test_new_uuid_form() -> None:
    """The uuid is upper case and in braces, as Tableau writes it."""
    assert re.fullmatch(r"\{[0-9A-F-]{36}\}", _new_uuid())
    assert _new_uuid() != _new_uuid()


@pytest.mark.parametrize(
    ("entries", "written"),
    [
        ("<SheetIdentifierTracking />", True),
        ("<ManifestByVersion />", True),
        ("<_.fcp.X.true...SheetIdentifierTracking />", True),
        ("<WindowsPersistSimpleIdentifiers />", False),
        (None, False),
    ],
)
def test_add_simple_id_follows_the_manifest(entries: str | None, written: bool) -> None:
    manifest = "" if entries is None else f"<{_MANIFEST}>{entries}</{_MANIFEST}>"
    root = etree.fromstring(f"<workbook>{manifest}<worksheet /></workbook>")
    sheet = root.find("worksheet")
    assert sheet is not None

    _add_simple_id(root, sheet, _SHEET_IDS)

    ids = sheet.findall("simple-id")
    if written:
        assert len(ids) == 1
        assert re.fullmatch(r"\{[0-9A-F-]{36}\}", ids[0].get("uuid", ""))
    else:
        assert ids == []
    assert _manifest_has(root, _SHEET_IDS) is written


def test_declare_marks_adds_heatmap_once() -> None:
    root = etree.fromstring(
        f"<workbook><{_MANIFEST}><Alpha /><Zulu /></{_MANIFEST}></workbook>"
    )
    _declare_marks(root, "Bar", "Heatmap")
    _declare_marks(root, "Heatmap")

    manifest = root.find(_MANIFEST)
    assert manifest is not None
    assert [child.tag for child in manifest] == ["Alpha", "Heatmap", "Zulu"]


def test_declare_marks_keeps_manifest_by_version() -> None:
    root = etree.fromstring(
        f"<workbook><{_MANIFEST}><ManifestByVersion /></{_MANIFEST}></workbook>"
    )
    before = etree.tostring(root)
    _declare_marks(root, "Heatmap")
    assert etree.tostring(root) == before


def test_declare_marks_without_heatmap_adds_no_manifest() -> None:
    root = etree.fromstring("<workbook><worksheets /></workbook>")
    _declare_marks(root, "Bar")
    assert root.find(_MANIFEST) is None
