"""Tests for the URL action placeholders and the rename of a field's caption."""

import re
from html import escape

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_columns import _editable_column
from tableau_local_mcp.field_rename import (
    _link_captions,
    _placeholder_re,
    _rename_field,
    _Renamed,
)
from tableau_local_mcp.formula_fields import _check_new_field_name


@pytest.mark.parametrize(
    "text",
    [
        "<Region>",
        "<[Region]>",
        "<ATTR(Region)>",
        "<ATTR([Region])>",
        "%3CRegion%3E",
        "%3C%5BRegion%5D%3E",
        "%3cATTR%28Region%29%3e",
    ],
)
def test_placeholder_forms(text: str) -> None:
    found = _placeholder_re(re.escape("Region")).search(f"https://x/?r={text}&s=1")
    assert found is not None
    assert found["name"] == "Region"


@pytest.mark.parametrize(
    "text",
    ["<[federated.x].[none:Region:nk]>", "<Regions>", "<[ds].[Region]~na>"],
)
def test_placeholder_no_match(text: str) -> None:
    assert _placeholder_re(re.escape("Region")).search(text) is None


def test_link_captions() -> None:
    captions = _link_captions("https://x/?r=<[Region]>&s=%3CATTR(Sales)%3E")
    assert captions == ["Region", "Sales", "ATTR(Sales)"]


def test_link_captions_name_with_parentheses() -> None:
    assert "Sales (EUR)" in _link_captions("https://x/?r=<Sales (EUR)>")
    assert "Profit(%)" in _link_captions("https://x/?r=<Profit(%)>")


def test_link_captions_each_name_once() -> None:
    captions = _link_captions("https://x/?a=<Region>&b=<[Region]>&c=%3CRegion%3E")
    assert captions == ["Region"]


def _col(
    name: str, caption: str = "", inner: str = "", datatype: str = "string"
) -> str:
    cap = f" caption='{escape(caption)}'" if caption else ""
    role = "measure" if datatype == "real" else "dimension"
    kind = "quantitative" if datatype == "real" else "nominal"
    return (
        f"<column{cap} datatype='{datatype}' name='{name}' role='{role}' "
        f"type='{kind}'>{inner}</column>"
    )


def _sales(region: str = "Region", extra: str = "") -> str:
    """The datasource whose field ``[rgn]`` is renamed."""
    return (
        "<datasource caption='Sales' name='sales'>"
        "<connection class='hyper'><relation name='t' table='[t]' type='table'>"
        "<columns><column datatype='string' name='cust_rgn_cd'/></columns>"
        "</relation></connection>"
        + _col("[rgn]", region)
        + _col("[amt]", "Amount", datatype="real")
        + _col(
            "[Calculation_1]",
            "Net",
            "<calculation class='tableau' formula='[amt] * 2'/>",
            "real",
        )
        + extra
        + "</datasource>"
    )


_OTHER = "<datasource caption='Other' name='other'>" + _col("[o]", "Region")
_OTHER += "</datasource>"
_OTHER_NO_CAPTION = "<datasource name='other'>" + _col("[Region]") + "</datasource>"


def _sheet(name: str, *datasources: str) -> str:
    names = "".join(f"<datasource name='{d}'/>" for d in datasources)
    return (
        f"<worksheet name='{name}'><table><view><datasources>{names}</datasources>"
        "<datasource-dependencies datasource='sales'>"
        + _col("[rgn]", "Region")
        + "</datasource-dependencies>"
        "<filter class='categorical' column='[sales].[none:rgn:nk]'/>"
        "</view><rows>[sales].[none:rgn:nk]</rows></table></worksheet>"
    )


def _action(
    caption: str,
    sheet: str | None = "S1",
    captions: str | None = None,
    link: str | None = None,
    command: str = "tsc:brush",
) -> str:
    source = (
        "<source type='sheet'/>"
        if sheet is None
        else f"<source type='sheet' worksheet='{sheet}'/>"
    )
    body = "" if link is None else f"<link caption='x' expression='{escape(link)}'/>"
    if captions is not None:
        body += (
            f"<command command='{command}'>"
            f"<param name='field-captions' value='{escape(captions)}'/></command>"
        )
    return (
        f"<action caption='{caption}' name='[{caption}]'>"
        f"<activation type='on-select'/>{source}{body}</action>"
    )


def _workbook(
    datasources: tuple[str, ...] = (),
    sheets: tuple[str, ...] = (),
    actions: tuple[str, ...] = (),
    dashboards: str = "",
) -> etree._Element:
    return etree.fromstring(
        "<workbook><datasources>"
        + "".join(datasources or (_sales(),))
        + "</datasources><worksheets>"
        + "".join(sheets or (_sheet("S1", "sales"),))
        + "</worksheets>"
        + (f"<dashboards>{dashboards}</dashboards>" if dashboards else "")
        + "<actions>"
        + "".join(actions)
        + "</actions></workbook>"
    )


def _ds(root: etree._Element, name: str = "sales") -> etree._Element:
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None
    return found


def _rename(root: etree._Element, new: str, column: str = "[rgn]") -> _Renamed:
    ds = _ds(root)
    col = ds.find(f"column[@name='{column}']")
    assert col is not None
    return _rename_field(root, ds, col, new)


def _param(root: etree._Element, caption: str) -> str:
    param = root.find(f".//action[@caption='{caption}']/command/param")
    assert param is not None
    return param.get("value", "")


def _link(root: etree._Element, caption: str) -> str:
    link = root.find(f".//action[@caption='{caption}']/link")
    assert link is not None
    return link.get("expression", "")


def test_caption_on_column_and_every_copy() -> None:
    action_copy = (
        "<datasource-dependencies datasource='sales'>"
        + _col("[rgn]", "Region")
        + "</datasource-dependencies>"
    )
    story = (
        "<dashboard name='Story 1' type='storyboard'><zones><zone id='1' "
        "type-v2='flipboard'><flipboard><story-points><story-point id='1'>"
        "<currentDeltas><worksheet name='S1'>"
        "<datasource-dependencies datasource='sales'>"
        + _col("[rgn]", "Region")
        + "</datasource-dependencies></worksheet></currentDeltas></story-point>"
        "</story-points></flipboard></zone></zones></dashboard>"
    )
    root = _workbook(actions=(action_copy,), dashboards=story)
    result = _rename(root, "VAT")
    assert result.copies == 2
    captions = [
        c.get("caption") for c in root.iter("column") if c.get("name") == "[rgn]"
    ]
    # Document order: datasource, sheet copy, story point copy, action copy
    assert captions == ["VAT", "VAT", "Region", "VAT"]
    assert result.untouched == ["story 'Story 1'"]


def test_references_stay_on_the_internal_name() -> None:
    root = _workbook()
    _rename(root, "VAT")
    _rename(root, "Total", "[amt]")
    calc = root.find(".//calculation")
    filt = root.find(".//filter")
    rows = root.find(".//rows")
    assert calc is not None and filt is not None and rows is not None
    assert calc.get("formula") == "[amt] * 2"
    assert filt.get("column") == "[sales].[none:rgn:nk]"
    assert rows.text == "[sales].[none:rgn:nk]"


@pytest.mark.parametrize("command", ["tsc:brush", "tsc:tsl-filter"])
@pytest.mark.parametrize(
    ("old", "before", "after"),
    [
        ("Region", "Region,MONTH(Region)", "VAT,MONTH(VAT)"),
        ("Area, sales", "Amount,Area, sales", "Amount,VAT"),
    ],
)
def test_field_captions_renamed(
    old: str, before: str, after: str, command: str
) -> None:
    root = _workbook(
        datasources=(_sales(old),),
        actions=(_action("Mark", captions=before, command=command),),
    )
    result = _rename(root, "VAT")
    assert _param(root, "Mark") == after
    assert result.actions == ["Mark"]


@pytest.mark.parametrize("old", ["Area", "sales"])
def test_part_of_a_caption_with_a_comma_is_no_entry(old: str) -> None:
    other = _col("[as]", "Area, sales", datatype="real")
    root = _workbook(
        datasources=(_sales(old, extra=other),),
        actions=(_action("Mark", captions="Amount,Area, sales"),),
    )
    # A name with a comma is refused when an action names the field: it isn't here
    result = _rename(root, "Zone, west")
    assert _param(root, "Mark") == "Amount,Area, sales"
    assert result.actions == []


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("<Region>", "<VAT>"),
        ("<[Region]>", "<[VAT]>"),
        ("<ATTR(Region)>", "<ATTR(VAT)>"),
        ("<ATTR([Region])>", "<ATTR([VAT])>"),
        ("%3CRegion%3E", "%3CVAT%3E"),
        ("%3C%5BRegion%5D%3E", "%3C%5BVAT%5D%3E"),
        ("%3cATTR%28Region%29%3e", "%3cATTR%28VAT%29%3e"),
    ],
)
def test_url_placeholders_renamed(before: str, after: str) -> None:
    root = _workbook(actions=(_action("Open", link=f"https://x/?r={before}&s=1"),))
    result = _rename(root, "VAT")
    assert _link(root, "Open") == f"https://x/?r={after}&s=1"
    assert result.actions == ["Open"]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("%3CRegion%3E", "%3CSales%20Region%3E"),
        ("%3CATTR%28Region%29%3E", "%3CATTR%28Sales%20Region%29%3E"),
        ("<Region>", "<Sales Region>"),
    ],
)
def test_encoded_placeholder_gets_encoded_name(before: str, after: str) -> None:
    root = _workbook(actions=(_action("Open", link=f"https://x/?r={before}"),))
    _rename(root, "Sales Region")
    assert _link(root, "Open") == f"https://x/?r={after}"


def test_url_action_inside_the_datasource_renamed() -> None:
    inner = f"<actions>{_action('Inner', link='https://x/?r=<Region>')}</actions>"
    root = _workbook(datasources=(_sales(extra=inner),))
    result = _rename(root, "VAT")
    assert _link(root, "Inner") == "https://x/?r=<VAT>"
    assert result.actions == ["Inner"]


def _two_datasources(*sheets: str, other: str = _OTHER) -> etree._Element:
    return _workbook(
        datasources=(_sales(), other),
        sheets=sheets,
        actions=(
            _action("Mark", "S1", captions="Region", link="https://x/?r=<Region>"),
            _action("Elsewhere", "S2", captions="Region"),
        ),
    )


@pytest.mark.parametrize("other", [_OTHER, _OTHER_NO_CAPTION])
def test_shared_action_keeps_the_old_name(other: str) -> None:
    root = _two_datasources(
        _sheet("S1", "sales", "other"), _sheet("S2", "other"), other=other
    )
    result = _rename(root, "VAT")
    assert _param(root, "Mark") == "Region,VAT"
    assert _link(root, "Mark") == "https://x/?r=<Region>"
    assert result.actions == ["Mark"]
    assert result.kept == ["Mark"]
    assert _param(root, "Elsewhere") == "Region"


def test_other_datasource_not_on_the_sheets_changes_nothing_shared() -> None:
    root = _two_datasources(_sheet("S1", "sales"), _sheet("S2", "other"))
    result = _rename(root, "VAT")
    assert _param(root, "Mark") == "VAT"
    assert _link(root, "Mark") == "https://x/?r=<VAT>"
    assert result.kept == []
    assert _param(root, "Elsewhere") == "Region"


@pytest.mark.parametrize(
    ("sheets", "after"),
    [
        ((_sheet("S1", "sales"),), "VAT"),
        ((_sheet("S1", "sales"), _sheet("S2", "other")), "Region,VAT"),
    ],
)
def test_action_without_source_sheets(sheets: tuple[str, ...], after: str) -> None:
    root = _workbook(
        datasources=(_sales(), _OTHER),
        sheets=sheets,
        actions=(_action("Any", None, captions="Region"),),
    )
    _rename(root, "VAT")
    assert _param(root, "Any") == after


def test_web_page_and_story_point_only_reported() -> None:
    dashboards = (
        "<dashboard name='Dash'><zones>"
        "<zone id='2' type-v2='web' url='https://x/?r=&lt;Region&gt;'/></zones>"
        "</dashboard><dashboard name='Story 1' type='storyboard'><zones>"
        "<zone id='1' type-v2='flipboard'><flipboard><story-points><story-point id='1'>"
        "<currentDeltas><worksheet name='S1'><filter caption='Region'/></worksheet>"
        "</currentDeltas></story-point></story-points></flipboard></zone></zones>"
        "</dashboard>"
    )
    root = _workbook(dashboards=dashboards)
    result = _rename(root, "VAT")
    zone = root.find(".//zone[@type-v2='web']")
    assert zone is not None
    assert zone.get("url") == "https://x/?r=<Region>"
    assert result.untouched == ["dashboard 'Dash'", "story 'Story 1'"]


def test_same_name_changes_nothing() -> None:
    root = _workbook(actions=(_action("Mark", captions="Region"),))
    assert _rename(root, " Region ") == _Renamed("Region", "Region")
    assert _param(root, "Mark") == "Region"


@pytest.mark.parametrize("new", ["region", "rgn"])
def test_other_case_and_internal_name_are_written(new: str) -> None:
    root = _workbook()
    _rename(root, new)
    col = _ds(root).find("column[@name='[rgn]']")
    assert col is not None
    assert col.get("caption") == new


@pytest.mark.parametrize("new", ["Amount", "amt", "Net"])
def test_name_of_another_field_refused(new: str) -> None:
    root = _workbook()
    with pytest.raises(ToolFailure) as exc:
        _rename(root, new)
    assert str(exc.value) == (
        f"A field named '{new}' already exists in datasource 'Sales'. "
        "Use a different name."
    )


def test_blank_name_refused() -> None:
    with pytest.raises(ToolFailure, match="can't be blank"):
        _rename(_workbook(), "  ")


@pytest.mark.parametrize("new", ["Area, sales", "A<B"])
def test_list_character_refused_when_an_action_names_the_field(new: str) -> None:
    root = _workbook(actions=(_action("Mark", captions="Amount,Region"),))
    with pytest.raises(ToolFailure) as exc:
        _rename(root, new)
    assert str(exc.value) == (
        f"'{new}' has a character a caption list or a link can't hold "
        "(, < > [ ]), and action 'Mark' names 'Region'. "
        "Choose a name without these characters."
    )
    assert _param(root, "Mark") == "Amount,Region"


@pytest.mark.parametrize("new", ["Area, sales", "A<B"])
def test_list_character_written_when_no_action_names_the_field(new: str) -> None:
    root = _workbook(actions=(_action("Mark", captions="Amount"),))
    result = _rename(root, new)
    assert result.new == new
    assert result.actions == []


def test_shared_link_allows_list_characters() -> None:
    root = _workbook(
        datasources=(_sales(), _OTHER),
        sheets=(_sheet("S1", "sales", "other"),),
        actions=(_action("Open", link="https://x/?r=<Region>"),),
    )
    result = _rename(root, "Area, sales")
    assert _link(root, "Open") == "https://x/?r=<Region>"
    assert result.kept == ["Open"]


def test_field_stored_only_as_raw_connection_column() -> None:
    root = _workbook()
    ds = _ds(root)
    col = _editable_column(ds, "cust_rgn_cd")
    assert col is not None
    _rename_field(root, ds, col, "Customer region")
    assert col.get("caption") == "Customer region"
    raw = ds.find("connection//column[@name='cust_rgn_cd']")
    assert raw is not None
    assert raw.get("caption") is None
    _rename_field(root, ds, col, "cust_rgn_cd")
    assert col.get("caption") == "cust_rgn_cd"


def test_name_check_skips_the_raw_column_of_a_detached_field() -> None:
    root = _workbook()
    ds = _ds(root)
    raw = ds.find("connection//column[@name='cust_rgn_cd']")
    assert raw is not None
    own = etree.Element("column", name="[cust_rgn_cd]")
    assert _check_new_field_name(ds, "cust_rgn_cd", "Sales", own=own) == "cust_rgn_cd"
    with pytest.raises(ToolFailure):
        _check_new_field_name(ds, "cust_rgn_cd", "Sales")


@pytest.mark.parametrize(
    ("name", "calculation"),
    [
        (
            "[Region (group)]",
            "<calculation class='categorical-bin' column='[rgn]' new-bin='true'>"
            "<bin value='&quot;A&quot;'><value>&quot;x&quot;</value></bin>"
            "</calculation>",
        ),
        (
            "[Amount (bin)]",
            "<calculation class='bin' decimals='0' formula='[amt]' peg='0' size='10'/>",
        ),
    ],
)
def test_group_and_bin_renamed(name: str, calculation: str) -> None:
    field = _col(name, "Grouped", calculation)
    copy = (
        "<worksheet name='S2'><table><view><datasources><datasource name='sales'/>"
        f"</datasources><datasource-dependencies datasource='sales'>{field}"
        "</datasource-dependencies></view></table></worksheet>"
    )
    root = _workbook(
        datasources=(_sales(extra=field),), sheets=(_sheet("S1", "sales"), copy)
    )
    result = _rename(root, "Buckets", name)
    captions = [c.get("caption") for c in root.iter("column") if c.get("name") == name]
    assert captions == ["Buckets", "Buckets"]
    assert result.copies == 1
