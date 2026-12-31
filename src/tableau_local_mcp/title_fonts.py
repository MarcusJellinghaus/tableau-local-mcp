"""Changing the fonts of titles and text runs that are already in a workbook."""

from lxml import etree

from tableau_local_mcp.dashboard_xml import _check_font, _set_layout_title


def _set_run_fonts(
    runs: list[etree._Element],
    font_size: str | None,
    font_color: str | None,
    font_name: str | None = None,
) -> None:
    """Set the given fonts on every run; a setting not given stays."""
    for run in runs:
        if font_name:
            run.set("fontname", font_name)
        if font_size is not None:
            run.set("fontsize", font_size)
        if font_color is not None:
            run.set("fontcolor", font_color)


def _restyle_title(
    parent: etree._Element,
    font_size: str | None,
    font_color: str | None,
    font_name: str | None,
) -> None:
    """Set the fonts of a dashboard's or worksheet's title.

    A title without text gets <Sheet Name>, so it keeps showing the sheet's name.
    Otherwise only the font attributes change, so the text, its bold and italic parts
    and its separate runs stay. ``_check_font`` runs first, so a bad font size or
    colour leaves the parent as it was.
    """
    _check_font(font_size, font_color)
    runs = parent.findall("layout-options/title/formatted-text/run")
    if not any((run.text or "").strip() for run in runs):
        _set_layout_title(parent, "<Sheet Name>", font_size, font_color, font_name)
        return
    _set_run_fonts(runs, font_size, font_color, font_name)
