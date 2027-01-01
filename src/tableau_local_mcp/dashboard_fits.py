"""Fits of sheets on a dashboard: the ``<zoom>`` in the dashboard window's viewpoints.

The fit set in a sheet's own tab isn't taken over by a dashboard; only the
``<zoom>`` in the dashboard's ``<viewpoint>`` of that sheet counts. Plain XML
helpers: the module imports nothing from the package.
"""

from lxml import etree


def _dashboard_window(root: etree._Element, name: str) -> etree._Element | None:
    """Return the window of the named dashboard, or None without one."""
    return next(
        (
            w
            for w in root.findall("./windows/window")
            if w.get("class") == "dashboard" and w.get("name") == name
        ),
        None,
    )


def _fit_word(vp: etree._Element | None) -> str:
    """Name the fit a viewpoint stores, as the ``fit`` input takes it.

    Returns:
        The word, or "" without a viewpoint, a zoom or a known zoom type.
    """
    zoom = vp.find("zoom") if vp is not None else None
    zoom_type = zoom.get("type", "") if zoom is not None else ""
    return zoom_type if zoom_type in _FIT_WORDS else ""


def _dashboard_fits(root: etree._Element, dashboard_name: str) -> dict[str, str]:
    """Read the fits of the sheets on a dashboard.

    Returns:
        The fit word of each sheet that has one.
    """
    window = _dashboard_window(root, dashboard_name)
    if window is None:
        return {}
    return {
        vp.get("name", ""): word
        for vp in window.findall("viewpoints/viewpoint")
        if (word := _fit_word(vp))
    }


def _add_viewpoint(
    root: etree._Element, dashboard_name: str, sheet: str
) -> etree._Element | None:
    """Add ``<viewpoint name=sheet>`` to the dashboard's window, once.

    ``<viewpoints>`` is created as the window's first child when missing, as the
    schema orders it.

    Returns:
        The sheet's viewpoint, existing or new; None when the dashboard has no window.
    """
    win = _dashboard_window(root, dashboard_name)
    if win is None:
        return None
    vps = win.find("viewpoints")
    if vps is None:
        vps = etree.Element("viewpoints")
        win.insert(0, vps)
    for vp in vps.findall("viewpoint"):
        if vp.get("name") == sheet:
            return vp
    return etree.SubElement(vps, "viewpoint", name=sheet)


def _write_zoom(vp: etree._Element, zoom_type: str | None) -> bool:
    """Write ``<zoom type=…/>`` in a viewpoint, or remove it for ``None``.

    A new ``<zoom>`` goes after an optional ``<current-page>``, else first.

    Returns:
        Whether the viewpoint changed.
    """
    zoom = vp.find("zoom")
    if zoom_type is None:
        if zoom is None:
            return False
        vp.remove(zoom)
        return True
    if zoom is None:
        zoom = etree.Element("zoom")
        page = vp.find("current-page")
        if page is not None:
            page.addnext(zoom)
        else:
            vp.insert(0, zoom)
    elif zoom.get("type") == zoom_type:
        return False
    zoom.set("type", zoom_type)
    return True


_COVERS: dict[str | None, frozenset[str]] = {
    None: frozenset(),
    "fit-width": frozenset({"width"}),
    "fit-height": frozenset({"height"}),
    "entire-view": frozenset({"width", "height"}),
}
_ZOOM_FOR = {dims: zoom for zoom, dims in _COVERS.items() if zoom is not None}
_FIT_WORDS = {
    "fit-width": "Fit Width",
    "fit-height": "Fit Height",
    "entire-view": "Entire View",
}


def _apply_fits(
    root: etree._Element,
    dashboard_name: str,
    needs: dict[str, set[str]],
    named: bool = False,
) -> str:
    """Let sheets stretch on a dashboard: the fit each one needs, merged with its own.

    ``needs`` maps a sheet to the directions it must fill, ``{"width"}``,
    ``{"height"}`` or both. A fit the sheet already has on the dashboard is kept
    when it covers them; else both are combined, width and height to Entire View.
    With ``named``, the note names the dashboard, for replies of tools that can
    change several dashboards.

    Returns:
        The note naming each sheet whose fit was set, and the sheets left without
        one since the dashboard has no window; "" when nothing changed.
    """
    set_fits: list[str] = []
    no_window: list[str] = []
    for sheet, dims in needs.items():
        vp = _add_viewpoint(root, dashboard_name, sheet)
        if vp is None:
            no_window.append(f"'{sheet}'")
            continue
        zoom = vp.find("zoom")
        have = _COVERS.get(zoom.get("type") if zoom is not None else None, frozenset())
        if dims <= have:
            continue
        zoom_type = _ZOOM_FOR[frozenset(have | dims)]
        _write_zoom(vp, zoom_type)
        set_fits.append(f"'{sheet}' {_FIT_WORDS[zoom_type]}")
    notes = []
    if set_fits:
        board = f"dashboard '{dashboard_name}'" if named else "this dashboard"
        notes.append(f"Fit on {board}: " + ", ".join(set_fits) + ".")
    if no_window:
        notes.append(
            f"Dashboard '{dashboard_name}' has no window, so no fit was set for "
            + ", ".join(no_window)
            + "."
        )
    return " ".join(notes)
