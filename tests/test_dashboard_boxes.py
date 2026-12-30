"""The x/y/w/h shares of dashboard zones: child boxes and moving a zone."""

from lxml import etree

from tableau_local_mcp.dashboard_boxes import _child_boxes, _move_zone

# --- _child_boxes ---


def test_two_halves() -> None:
    boxes = _child_boxes((0, 0, 100000, 100000), "horz", [600, 600], 1200)
    assert boxes == [(0, 0, 50000, 100000), (50000, 0, 50000, 100000)]


def test_three_children_fill_the_container() -> None:
    box = (1000, 2000, 98000, 50000)
    boxes = _child_boxes(box, "vert", [300, 300, 300], 900)
    assert [b[0] for b in boxes] == [1000] * 3
    assert [b[2] for b in boxes] == [98000] * 3
    assert boxes[0][1] == 2000
    assert sum(b[3] for b in boxes) == 50000
    assert boxes[2][1] + boxes[2][3] == 52000


def test_a_zero_extent_gets_at_least_one() -> None:
    boxes = _child_boxes((0, 0, 100000, 100000), "horz", [600, 0, 600], 1200)
    assert [b[2] for b in boxes] == [50000, 1, 50000]


# --- _move_zone ---


def test_move_zone_scales_nested_zones_with_their_container() -> None:
    zone = etree.fromstring(
        "<zone x='0' y='0' w='100' h='100'>"
        "<zone x='0' y='0' w='50' h='100'><zone x='50' y='25' w='50' h='75'/></zone>"
        "</zone>"
    )
    _move_zone(zone, (1000, 2000, 200, 400))
    assert [zone.get(k) for k in "xywh"] == ["1000", "2000", "200", "400"]
    inner, deepest = zone[0], zone[0][0]
    assert [inner.get(k) for k in "xywh"] == ["1000", "2000", "100", "400"]
    assert [deepest.get(k) for k in "xywh"] == ["1100", "2100", "100", "300"]
