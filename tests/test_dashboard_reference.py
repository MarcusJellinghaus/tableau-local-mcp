"""The reference size of a dashboard: fixed, minimum, maximum or the default."""

from lxml import etree

from tableau_local_mcp.dashboard_reference import _FALLBACK, RefSize, _reference_size


def _size(**attrs: str) -> etree._Element:
    return etree.Element("size", {k.replace("_", "-"): v for k, v in attrs.items()})


def test_fixed_size_is_exact() -> None:
    size = _size(minwidth="1000", maxwidth="1000", minheight="800", maxheight="800")
    assert _reference_size(size) == RefSize(1000, 800, True, "")


def test_no_size_uses_the_fallback() -> None:
    ref = _reference_size(None)
    assert (ref.width, ref.height) == _FALLBACK
    assert not ref.exact
    assert "1200×900" in ref.note


def test_automatic_size_uses_the_fallback() -> None:
    ref = _reference_size(_size(sizing_mode="automatic"))
    assert (ref.width, ref.height, ref.exact) == (1200, 900, False)
    assert ref.note


def test_range_with_minimum() -> None:
    size = _size(
        sizing_mode="range",
        minwidth="800",
        minheight="600",
        maxwidth="1600",
        maxheight="1200",
    )
    ref = _reference_size(size)
    assert (ref.width, ref.height, ref.exact) == (800, 600, False)
    assert "800×600" in ref.note
    assert "minimum" in ref.note


def test_range_with_only_maximum() -> None:
    ref = _reference_size(_size(sizing_mode="range", maxwidth="1600", maxheight="1000"))
    assert (ref.width, ref.height, ref.exact) == (1600, 1000, False)
    assert "maximum" in ref.note


def test_half_a_minimum_falls_back_per_dimension() -> None:
    ref = _reference_size(_size(sizing_mode="range", minwidth="700"))
    assert (ref.width, ref.height, ref.exact) == (700, 900, False)
    assert "700×900" in ref.note


def test_range_with_equal_bounds_is_not_exact() -> None:
    size = _size(
        sizing_mode="range",
        minwidth="1000",
        maxwidth="1000",
        minheight="700",
        maxheight="700",
    )
    ref = _reference_size(size)
    assert (ref.width, ref.height, ref.exact) == (1000, 700, False)
    assert ref.note


def test_one_fixed_dimension_is_not_exact() -> None:
    ref = _reference_size(_size(minwidth="1000", maxwidth="1000", minheight="500"))
    assert (ref.width, ref.height, ref.exact) == (1000, 500, False)
    assert ref.note
