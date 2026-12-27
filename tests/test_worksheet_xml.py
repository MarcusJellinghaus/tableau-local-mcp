"""Tests for the worksheet helpers in worksheet_xml."""

import re

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _add_dependencies, _resolve_field_full
from tableau_local_mcp.worksheet_xml import (
    _color_field,
    _datasource_note,
    _first_pane,
    _mark_class,
    _palette_encoding,
    _pie_without_angle,
    _set_mark_labels,
    _worksheet_window,
)

_DS = (
    "<datasource caption='Sales Data' name='federated.1'>"
    "<column datatype='real' name='[Amount]' role='measure' type='quantitative'/>"
    "</datasource>"
)


def test_add_dependencies_writes_everything_once() -> None:
    """An empty view gets datasources, dependencies, column and column-instance, once."""
    ds = etree.fromstring(_DS)
    info = _resolve_field_full("Amount", ds, "federated.1")
    assert info is not None
    view = etree.Element("view")

    _add_dependencies(view, ds, [info])
    first = etree.tostring(view)
    _add_dependencies(view, ds, [info])

    assert etree.tostring(view) == first
    assert [c.tag for c in view] == ["datasources", "datasource-dependencies"]
    ref = view.find("datasources/datasource")
    assert ref is not None
    assert (ref.get("caption"), ref.get("name")) == ("Sales Data", "federated.1")
    deps = view.find("datasource-dependencies")
    assert deps is not None
    assert deps.get("datasource") == "federated.1"
    assert [c.tag for c in deps] == ["column", "column-instance"]
    assert deps[0].get("name") == "[Amount]"
    assert {str(k): str(v) for k, v in deps[1].attrib.items()} == {
        "column": "[Amount]",
        "derivation": "Sum",
        "name": "[sum:Amount:qk]",
        "pivot": "key",
        "type": "quantitative",
    }


def test_add_dependencies_goes_before_other_view_children() -> None:
    """Datasources and dependencies go before a filter already in the view."""
    ds = etree.fromstring(_DS)
    info = _resolve_field_full("Amount", ds, "federated.1")
    assert info is not None
    view = etree.fromstring("<view><filter class='categorical'/></view>")

    _add_dependencies(view, ds, [info])

    assert [c.tag for c in view] == [
        "datasources",
        "datasource-dependencies",
        "filter",
    ]


def _deps_after_two_calls(ds_xml: str, field: str) -> etree._Element:
    ds = etree.fromstring(ds_xml)
    info = _resolve_field_full(field, ds, "federated.1")
    assert info is not None
    view = etree.Element("view")
    _add_dependencies(view, ds, [info])
    _add_dependencies(view, ds, [info])
    deps = view.find("datasource-dependencies")
    assert deps is not None
    return deps


def test_add_dependencies_keeps_custom_sql_column_name() -> None:
    """A '(Custom SQL Query)' column is added once, and its instance names it in full."""
    deps = _deps_after_two_calls(
        "<datasource name='federated.1'>"
        "<column datatype='string' name='[Region (Custom SQL Query)]' role='dimension'"
        " type='nominal'/></datasource>",
        "Region",
    )

    columns = deps.findall("column")
    assert [c.get("name") for c in columns] == ["[Region (Custom SQL Query)]"]
    instances = deps.findall("column-instance")
    assert len(instances) == 1
    assert instances[0].get("column") == "[Region (Custom SQL Query)]"


def test_add_dependencies_writes_clean_column_for_raw_connection_column() -> None:
    """A field only in the connection gets one bracketed column with role and type."""
    deps = _deps_after_two_calls(
        "<datasource name='federated.1'><connection class='textscan'>"
        "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
        "<column datatype='string' name='Segment' ordinal='0'/>"
        "</columns></relation></connection></datasource>",
        "Segment",
    )

    columns = deps.findall("column")
    assert len(columns) == 1
    assert {str(k): str(v) for k, v in columns[0].attrib.items()} == {
        "datatype": "string",
        "name": "[Segment]",
        "role": "dimension",
        "type": "nominal",
    }
    instances = deps.findall("column-instance")
    assert len(instances) == 1
    assert instances[0].get("column") == "[Segment]"
    assert instances[0].get("name") == "[none:Segment:nk]"


def test_add_dependencies_writes_measure_column_for_raw_real_column() -> None:
    """A real field only in the connection gets one measure column and a sum instance."""
    deps = _deps_after_two_calls(
        "<datasource name='federated.1'><connection class='textscan'>"
        "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
        "<column datatype='real' name='Amount' ordinal='3'/>"
        "</columns></relation></connection></datasource>",
        "Amount",
    )

    columns = deps.findall("column")
    assert len(columns) == 1
    assert {str(k): str(v) for k, v in columns[0].attrib.items()} == {
        "datatype": "real",
        "name": "[Amount]",
        "role": "measure",
        "type": "quantitative",
    }
    instances = deps.findall("column-instance")
    assert len(instances) == 1
    assert instances[0].get("column") == "[Amount]"
    assert instances[0].get("name") == "[sum:Amount:qk]"
    assert instances[0].get("type") == "quantitative"


def test_worksheet_window_returns_existing_window_unchanged() -> None:
    """A sheet that has a window gets that window back, untouched."""
    root = etree.fromstring(
        "<workbook><windows>"
        "<window class='worksheet' name=\"Bob's Sheet\"/>"
        "</windows></workbook>"
    )
    before = etree.tostring(root)

    win = _worksheet_window(root, "Bob's Sheet")

    assert win is root.find("windows/window")
    assert etree.tostring(root) == before


def test_worksheet_window_creates_full_window() -> None:
    """A sheet without a window gets one with cards, visible by default.

    The root has no manifest, so the window gets no simple-id.
    """
    root = etree.fromstring("<workbook><windows/></workbook>")

    win = _worksheet_window(root, "Sheet 1")

    assert win.getparent() is root.find("windows")
    assert win.get("class") == "worksheet"
    assert win.get("name") == "Sheet 1"
    assert win.get("hidden") is None
    assert [c.get("type") for c in win.iterfind("cards/edge[@name='left']//card")] == [
        "pages",
        "filters",
        "marks",
    ]
    assert [c.get("type") for c in win.iterfind("cards/edge[@name='top']//card")] == [
        "columns",
        "rows",
        "title",
    ]
    assert win.find("simple-id") is None


def test_worksheet_window_gets_simple_id_when_declared() -> None:
    """With ManifestByVersion the new window gets a simple-id as its last child."""
    root = etree.fromstring(
        "<workbook><document-format-change-manifest><ManifestByVersion />"
        "</document-format-change-manifest><windows/></workbook>"
    )

    win = _worksheet_window(root, "Sheet 1")

    sid = win[-1]
    assert sid.tag == "simple-id"
    assert re.fullmatch(r"\{[0-9A-F-]{36}\}", sid.get("uuid", ""))


def test_worksheet_window_hidden_and_creates_windows() -> None:
    """hidden=True writes hidden='true'; a missing <windows> is created."""
    root = etree.fromstring("<workbook/>")

    win = _worksheet_window(root, "Sheet 1", hidden=True)

    assert win.get("hidden") == "true"
    assert win.getparent() is root.find("windows")


def test_worksheet_window_creates_windows_before_thumbnails() -> None:
    """A missing <windows> goes at its schema place, before <thumbnails>."""
    root = etree.fromstring("<workbook><worksheets/><thumbnails/></workbook>")

    _worksheet_window(root, "Sheet 1")

    assert [child.tag for child in root] == ["worksheets", "windows", "thumbnails"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("gantt bar", "GanttBar"),
        ("MAP", "Multipolygon"),
        ("Density", "Heatmap"),
        ("Bar", "Bar"),
    ],
)
def test_mark_class_maps_input_names_ignoring_case(name: str, expected: str) -> None:
    """Input names map to the schema's mark class, whatever their case."""
    assert _mark_class(name) == expected


def test_mark_class_unknown_name_raises() -> None:
    """An unknown name raises, listing the input names."""
    with pytest.raises(
        ToolFailure, match=r"Invalid mark type 'Blob'\. Use: .*Gantt Bar"
    ):
        _mark_class("Blob")


def test_first_pane_returns_existing_pane() -> None:
    """A table with a pane gets that pane back, untouched."""
    table = etree.fromstring("<table><panes><pane id='1'/><pane/></panes></table>")
    before = etree.tostring(table)

    pane = _first_pane(table)

    assert pane.get("id") == "1"
    assert etree.tostring(table) == before


def test_first_pane_creates_pane_inside_empty_panes() -> None:
    """An empty <panes> gets one pane holding view and mark, and no second <panes>."""
    table = etree.fromstring("<table><view/><style/><panes/><rows/></table>")

    pane = _first_pane(table)

    assert [c.tag for c in table] == ["view", "style", "panes", "rows"]
    assert pane.getparent() is table.find("panes")
    assert [c.tag for c in pane] == ["view", "mark"]
    assert pane.xpath("view/breakdown[@value='auto'] and mark[@class='Automatic']")


def test_first_pane_creates_missing_panes_in_table_order() -> None:
    """A table without <panes> gets it after <style> and before <rows>."""
    table = etree.fromstring("<table><view/><style/><rows/><cols/></table>")

    _first_pane(table)

    assert [c.tag for c in table] == ["view", "style", "panes", "rows", "cols"]


def test_color_field_is_none_without_color_encoding() -> None:
    """A pane with other encodings but no <color> has no colour field."""
    table = etree.fromstring(
        "<table><panes><pane><encodings><size column='[ds].[sum:A:qk]'/>"
        "</encodings></pane></panes></table>"
    )

    assert _color_field(table) is None


def test_color_field_returns_first_color_column() -> None:
    """The column of the first pane's <color> is the colour field."""
    table = etree.fromstring(
        "<table><panes><pane><encodings><color column='[ds].[none:R:nk]'/>"
        "</encodings></pane></panes></table>"
    )

    assert _color_field(table) == "[ds].[none:R:nk]"


@pytest.mark.parametrize(
    ("pane", "expected"),
    [
        (
            "<mark class='Pie'/><encodings><size column='[ds].[sum:A:qk]'/></encodings>",
            True,
        ),
        ("<mark class='Pie'/>", True),
        (
            "<mark class='Pie'/><encodings><wedge-size column='[ds].[sum:A:qk]'/></encodings>",
            False,
        ),
        (
            "<mark class='Bar'/><encodings><size column='[ds].[sum:A:qk]'/></encodings>",
            False,
        ),
    ],
)
def test_pie_without_angle(pane: str, expected: bool) -> None:
    """Only a Pie without a <wedge-size> encoding lacks an angle."""
    table = etree.fromstring(f"<table><panes><pane>{pane}</pane></panes></table>")

    assert _pie_without_angle(table) is expected


def test_palette_encoding_twice_leaves_one_encoding() -> None:
    """A second call for the same field replaces the first encoding, in table/style."""
    table = etree.fromstring("<table><view/><panes/></table>")

    first = _palette_encoding(table, "[ds].[none:R:nk]")
    first.set("palette", "old")
    second = _palette_encoding(table, "[ds].[none:R:nk]")

    encodings = table.findall("style/style-rule[@element='mark']/encoding")
    assert encodings == [second]
    assert second.get("palette") is None
    assert (second.get("attr"), second.get("type")) == ("color", "palette")
    assert [c.tag for c in table] == ["view", "style", "panes"]


def test_palette_encoding_of_measure_is_interpolated() -> None:
    """A measure (ref ending in ':qk]') gets type 'interpolated'."""
    table = etree.fromstring("<table><view/></table>")

    assert _palette_encoding(table, "[ds].[sum:A:qk]").get("type") == "interpolated"


def _mark_formats(pane: etree._Element) -> list[tuple[str | None, str | None]]:
    """The (attr, value) pairs of the formats in the pane's mark style rules."""
    return [
        (f.get("attr"), f.get("value"))
        for f in pane.findall("style/style-rule[@element='mark']/format")
    ]


def test_set_mark_labels_show_appends_style_as_last_pane_child() -> None:
    """Showing on a pane without <style> creates it last, holding only the setting."""
    pane = etree.fromstring(
        "<pane><view/><mark class='Bar'/><encodings><text column='[x]'/></encodings>"
        "</pane>"
    )

    _set_mark_labels(pane, True)

    assert [c.tag for c in pane] == ["view", "mark", "encodings", "style"]
    style = pane.find("style")
    assert style is not None
    assert etree.tostring(style) == (
        b'<style><style-rule element="mark">'
        b'<format attr="mark-labels-show" value="true"/></style-rule></style>'
    )


def test_set_mark_labels_show_replaces_false_and_keeps_other_formats() -> None:
    """Every existing mark-labels-show goes; one 'true' is appended after other formats."""
    pane = etree.fromstring(
        "<pane><view/><mark class='Bar'/><style><style-rule element='mark'>"
        "<format attr='mark-labels-show' value='false'/>"
        "<format attr='mark-color' value='#FF0000'/>"
        "<format attr='mark-labels-show' value='false'/>"
        "</style-rule></style></pane>"
    )

    _set_mark_labels(pane, True)

    assert _mark_formats(pane) == [
        ("mark-color", "#FF0000"),
        ("mark-labels-show", "true"),
    ]
    assert len(pane.findall("style")) == 1
    assert len(pane.findall("style/style-rule")) == 1


def test_set_mark_labels_show_uses_existing_empty_rule() -> None:
    """An empty mark rule is used, not duplicated (an lxml element without children is falsy)."""
    pane = etree.fromstring(
        "<pane><view/><mark class='Bar'/><style><style-rule element='mark'/></style>"
        "</pane>"
    )

    _set_mark_labels(pane, True)

    assert len(pane.findall("style/style-rule[@element='mark']")) == 1
    assert _mark_formats(pane) == [("mark-labels-show", "true")]


def test_set_mark_labels_clear_removes_style_left_empty() -> None:
    """Clearing the only style content removes the rule and the pane's <style>."""
    pane = etree.fromstring(
        "<pane><view/><mark class='Bar'/><style><style-rule element='mark'>"
        "<format attr='mark-labels-show' value='true'/></style-rule></style></pane>"
    )

    _set_mark_labels(pane, False)

    assert pane.find("style") is None
    assert [c.tag for c in pane] == ["view", "mark"]


def test_set_mark_labels_clear_keeps_other_formats() -> None:
    """Clearing leaves the other formats of the mark rule."""
    pane = etree.fromstring(
        "<pane><view/><mark class='Bar'/><style><style-rule element='mark'>"
        "<format attr='mark-color' value='#FF0000'/>"
        "<format attr='mark-labels-show' value='true'/>"
        "</style-rule></style></pane>"
    )

    _set_mark_labels(pane, False)

    assert _mark_formats(pane) == [("mark-color", "#FF0000")]


def test_set_mark_labels_clear_without_style_changes_nothing() -> None:
    """Clearing on a pane without <style> leaves it as it was."""
    pane = etree.fromstring("<pane><view/><mark class='Bar'/></pane>")
    before = etree.tostring(pane)

    _set_mark_labels(pane, False)

    assert etree.tostring(pane) == before


def test_set_mark_labels_clear_without_mark_rule_changes_nothing() -> None:
    """Clearing on a pane whose <style> has no mark rule leaves it as it was."""
    pane = etree.fromstring("<pane><view/><mark class='Bar'/><style/></pane>")
    before = etree.tostring(pane)

    _set_mark_labels(pane, False)

    assert etree.tostring(pane) == before


def _workbook(*datasources: str) -> etree._Element:
    """A workbook root with these top-level datasources."""
    return etree.fromstring(
        f"<workbook><datasources>{''.join(datasources)}</datasources></workbook>"
    )


_PARAMETERS = "<datasource hasconnection='false' name='Parameters'/>"
_OTHER = "<datasource caption='Targets' name='federated.2'/>"


def test_datasource_note_empty_with_given_name() -> None:
    root = _workbook(_DS, _OTHER)
    ds = root.find("./datasources/datasource")
    assert ds is not None
    assert _datasource_note(root, "Sales Data", ds) == ""


def test_datasource_note_empty_with_one_datasource_and_parameters() -> None:
    root = _workbook(_PARAMETERS, _DS)
    ds = root.find("./datasources/datasource[@name='federated.1']")
    assert ds is not None
    assert _datasource_note(root, None, ds) == ""


def test_datasource_note_with_two_datasources() -> None:
    root = _workbook(_PARAMETERS, _DS, _OTHER)
    ds = root.find("./datasources/datasource[@name='federated.1']")
    assert ds is not None
    assert _datasource_note(root, None, ds) == "Datasource: 'Sales Data'."
