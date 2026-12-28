"""Sizes of a new child of a flow container that goes in without a size."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.dashboard_sizing import _set_child_size
from tableau_local_mcp.dashboard_xml import _add_zone

_FIXED = (
    "<size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200'"
    " sizing-mode='fixed'/>"
)
_AUTOMATIC = "<size sizing-mode='automatic'/>"
_REF_NOTE = "Pixels computed for 1200×900"

_BLANK = {"type-v2": "empty"}
_TEXT = {"type-v2": "text"}

_CHARTS = "<zone id='2' name='A'/><zone id='3' name='B'/>"
_FIXED_200 = (
    "<zone id='2' name='A' is-fixed='true' fixed-size='200'/><zone id='3' name='B'/>"
)
_EVEN = " layout-strategy-id='distribute-evenly'"


def _board(
    direction: str, children: str, strategy: str = "", size: str = _FIXED
) -> etree._Element:
    return etree.fromstring(
        "<workbook><dashboards><dashboard name='D'>"
        f"{size}<zones><zone id='1' type-v2='layout-flow' param='{direction}'"
        f" x='0' y='0' w='100000' h='100000'{strategy}>{children}</zone></zones>"
        "</dashboard></dashboards>"
        "<windows><window class='dashboard' name='D'><active/></window></windows>"
        "</workbook>"
    )


def _add(
    root: etree._Element, attrs: dict[str, str], refuse: bool = True
) -> tuple[etree._Element, list[str]]:
    db = root.find("dashboards/dashboard")
    zones = root.find("dashboards/dashboard/zones")
    container = root.find(".//zone[@id='1']")
    assert db is not None and zones is not None and container is not None
    new = _add_zone(container, zones, 0, 0, 1, 1, attrs)
    return container, _set_child_size(root, db, new, None, refuse)


def _fixed(zone: etree._Element) -> str | None:
    """Read a child's fixed size; None also checks that no ``is-fixed`` is left."""
    if zone.get("is-fixed") is None:
        assert zone.get("fixed-size") is None
        return None
    assert zone.get("is-fixed") == "true"
    return zone.get("fixed-size")


@pytest.mark.parametrize(
    ("direction", "children", "strategy", "attrs", "even", "fixed"),
    [
        ("horz", _CHARTS, _EVEN, _BLANK, True, [None, None, None]),
        ("vert", _CHARTS, _EVEN, _BLANK, True, [None, None, None]),
        ("vert", _CHARTS, _EVEN, _TEXT, False, ["450", None, None]),
        ("horz", _CHARTS, "", _BLANK, True, [None, None, None]),
        ("vert", _CHARTS, "", _TEXT, False, ["450", None, None]),
        ("horz", _FIXED_200, "", _BLANK, False, ["200", None, "500"]),
        ("vert", _FIXED_200, "", _BLANK, False, ["200", None, "350"]),
        ("vert", _FIXED_200, "", _TEXT, False, ["200", None, None]),
        (
            "horz",
            "<zone id='2' name='A' is-fixed='true' fixed-size='400'/>"
            "<zone id='3' name='B' is-fixed='true' fixed-size='500'/>",
            "",
            _BLANK,
            False,
            ["400", "500", "300"],
        ),
        ("horz", "", "", _BLANK, True, [None]),
        ("vert", "", "", _TEXT, False, [None]),
        (
            "vert",
            "<zone id='2' type-v2='title'/><zone id='3' name='A'/>",
            _EVEN,
            _BLANK,
            False,
            [None, None, "450"],
        ),
        (
            "vert",
            "<zone id='2' type-v2='text'/><zone id='3' type-v2='filter' param='[x]'/>",
            "",
            _BLANK,
            False,
            [None, None, "900"],
        ),
    ],
    ids=[
        "even_row_blank",
        "even_column_blank",
        "even_column_text",
        "no_sizes_blank",
        "no_sizes_column_text",
        "fixed_200_row_blank",
        "fixed_200_column_blank",
        "fixed_200_column_text",
        "all_fixed_300_left_blank",
        "empty_blank",
        "empty_column_text",
        "even_title_column_blank",
        "text_only_column_blank",
    ],
)
def test_new_child_without_a_size(
    direction: str,
    children: str,
    strategy: str,
    attrs: dict[str, str],
    even: bool,
    fixed: list[str | None],
) -> None:
    container, _ = _add(_board(direction, children, strategy), attrs)
    expected_strategy = "distribute-evenly" if even else None
    assert container.get("layout-strategy-id") == expected_strategy
    assert [_fixed(child) for child in container.findall("zone")] == fixed


def test_even_row_shares_its_width_in_thirds() -> None:
    container, _ = _add(_board("horz", _CHARTS, _EVEN), _BLANK)
    assert [c.get("w") for c in container.findall("zone")] == [
        "33333",
        "33333",
        "33334",
    ]


_FULL_ROW = (
    "<zone id='2' name='A' is-fixed='true' fixed-size='600'/>"
    "<zone id='3' name='B' is-fixed='true' fixed-size='600'/>"
)


def test_blank_in_a_full_row_of_a_fixed_size_dashboard_fails() -> None:
    with pytest.raises(ToolFailure, match="fill all 1200 px"):
        _add(_board("horz", _FULL_ROW), _BLANK)


def test_blank_in_a_full_row_of_an_automatic_dashboard_is_a_note() -> None:
    _, notes = _add(_board("horz", _FULL_ROW, size=_AUTOMATIC), _BLANK)
    assert any("fill all 1200 px" in note for note in notes)


_FULL_COLUMN = (
    "<zone id='2' name='A' is-fixed='true' fixed-size='900'/><zone id='3' name='B'/>"
)


def test_text_in_a_full_column_fails_when_refused() -> None:
    with pytest.raises(ToolFailure, match="fill all 900 px"):
        _add(_board("vert", _FULL_COLUMN), _TEXT)


def test_text_in_a_full_column_is_added_with_a_note_when_not_refused() -> None:
    container, notes = _add(_board("vert", _FULL_COLUMN), _TEXT, refuse=False)
    assert len(container.findall("zone")) == 3
    assert any("fill all 900 px" in note for note in notes)


_OVERFULL_COLUMN = (
    "<zone id='2' name='A' is-fixed='true' fixed-size='600'/>"
    "<zone id='3' name='B' is-fixed='true' fixed-size='500'/>"
)


def test_text_in_an_overfull_column_of_a_fixed_size_dashboard_gets_its_note() -> None:
    _, notes = _add(_board("vert", _OVERFULL_COLUMN), _TEXT, refuse=False)
    assert (
        "The sizes add up to 1100 px, more than the container's 900 px;"
        " Tableau cuts children off at the dashboard's fixed size."
    ) in notes
    assert not any("that small" in note for note in notes)


def test_text_in_an_overfull_column_of_an_automatic_dashboard_gets_its_note() -> None:
    _, notes = _add(
        _board("vert", _OVERFULL_COLUMN, size=_AUTOMATIC), _TEXT, refuse=False
    )
    assert any(note.endswith("when the dashboard is that small.") for note in notes)


def test_reference_note_for_a_plan_that_fixes_a_child() -> None:
    _, notes = _add(_board("horz", _FIXED_200, size=_AUTOMATIC), _BLANK)
    assert any(note.startswith(_REF_NOTE) for note in notes)


def test_no_reference_note_for_an_even_plan() -> None:
    _, notes = _add(_board("horz", _CHARTS, _EVEN, size=_AUTOMATIC), _BLANK)
    assert not any(note.startswith(_REF_NOTE) for note in notes)


def test_no_reference_note_for_a_text_in_an_empty_column() -> None:
    container, notes = _add(_board("vert", "", size=_AUTOMATIC), _TEXT)
    assert container.get("layout-strategy-id") is None
    assert notes == []


def test_a_fixed_sibling_stays_fixed() -> None:
    root = _board("vert", _FIXED_200)
    _add(root, _TEXT)
    sibling = root.find(".//zone[@id='2']")
    assert sibling is not None and _fixed(sibling) == "200"


def test_a_fixed_child_of_an_inner_container_keeps_its_pixels() -> None:
    root = _board(
        "horz",
        "<zone id='2' type-v2='layout-flow' param='vert'>"
        "<zone id='4' name='A' is-fixed='true' fixed-size='100'/>"
        "<zone id='5' name='C'/></zone><zone id='3' name='B'/>",
    )
    _add(root, _BLANK)
    inner = root.find(".//zone[@id='4']")
    assert inner is not None and _fixed(inner) == "100"
