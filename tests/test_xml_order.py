"""Tests for the child element order helpers and the dashboard zone kinds."""

import pytest
from lxml import etree

from tableau_local_mcp.xml_order import (
    _VIEW_PRECEDING,
    _ZONE_KINDS,
    _insert_after_last,
    _zone_kind,
)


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
