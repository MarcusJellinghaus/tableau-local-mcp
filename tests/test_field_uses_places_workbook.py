"""One field in each place of a dashboard, story or the workbook, found by the search."""

from collections.abc import Callable
from pathlib import Path

import pytest
from field_uses_place_case import _check_place, _edits, _Place
from lxml import etree
from schema_cases.schema_case import BASE_TWB, _replace_once

from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _Ctx, _find_uses, _Scanner
from tableau_local_mcp.workbook_io import _parse_workbook

_SALES = "federated.sales"
_AMOUNT = (_SALES, "[Amount]")
_REGION = (_SALES, "[Region]")
_REGION_SET = (_SALES, "[Region Set]")
_THRESHOLD = ("Parameters", "[Parameter 1]")

_REGION_KEY = "[federated.sales].[none:Region:nk]"
_PARAMETER = "[Parameters].[Parameter 1]"

# Anchors in BASE_TWB
_TITLE_ZONE = "<zone h='6000' id='4' type-v2='title' w='100000' x='0' y='0' />"
_DASHBOARDS_END = "    </dashboard>\n  </dashboards>"
_WORKSHEETS = "  <worksheets>"
_SALES_END = "    </datasource>\n  </datasources>"

_SOURCE = "<source dashboard='Dash' type='sheet' worksheet='Sheet 1' />"


def _on_dash(xml: str) -> Callable[[str], str]:
    """Return an edit that adds zones after the title zone of the dashboard Dash."""
    return lambda text: _replace_once(text, _TITLE_ZONE, _TITLE_ZONE + xml)


def _before_worksheets(xml: str) -> Callable[[str], str]:
    """Return an edit that adds workbook children right before <worksheets>."""
    return lambda text: _replace_once(text, _WORKSHEETS, f"  {xml}\n{_WORKSHEETS}")


def _actions(xml: str) -> Callable[[str], str]:
    """Return an edit that adds the workbook's own <actions>."""
    return _before_worksheets(f"<actions>{xml}</actions>")


def _with_region_set(text: str) -> str:
    """Add a set Region Set on Region to the Sales datasource."""
    group = (
        "<group caption='Region Set' name='[Region Set]' name-style='unqualified' "
        "user:ui-builder='filter-group'><groupfilter function='member' "
        "level='[Region]' member='&quot;East&quot;' /></group>"
    )
    return _replace_once(text, _SALES_END, group + _SALES_END)


def _link(expression: str) -> str:
    return (
        f"<link caption='Link' delimiter=',' escape='\\' expression='{expression}' "
        "include-null='true' multi-select='true' url-escape='true' />"
    )


def _zone(zone_id: str, kind: str, attrs: str = "", body: str = "") -> str:
    head = (
        f"<zone h='10000' id='{zone_id}' {attrs} type-v2='{kind}' w='20000' "
        "x='80000' y='0'"
    )
    return f"{head}>{body}</zone>" if body else f"{head} />"


_FILTER_CARD = _zone("6", "filter", f"name='Sheet 1' param='{_REGION_KEY}'")

_PHONE_SIZE = "<size sizing-mode='vscroll' />"


def _on_phone(xml: str) -> Callable[[str], str]:
    """Return an edit that adds zones to the Phone device layout of the dashboard Dash."""
    return lambda text: _replace_once(
        text, _PHONE_SIZE, f"{_PHONE_SIZE}<zones>{xml}</zones>"
    )


_STORY = (
    "    </dashboard>\n"
    "    <dashboard name='Story 1' type='storyboard'>"
    "<size maxheight='964' maxwidth='1016' minheight='964' minwidth='1016' "
    "sizing-mode='fixed' /><datasources /><zones>"
    "<zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>"
    "<flipboard active-id='1' show-nav-arrows='true'><story-points>"
    "<story-point captured-sheet='Sheet 1' id='1' /></story-points></flipboard>"
    f"</zone>{_FILTER_CARD}</zones>"
    "<simple-id uuid='{0B6A3E1C-6E2A-4C1F-9D43-2D8E5B7A9C10}' />\n"
    "    </dashboard>\n  </dashboards>"
)

_SHARED_FILTER = (
    "<shared-views><shared-view name='federated.sales'>"
    "<datasources><datasource caption='Sales' name='federated.sales' /></datasources>"
    "<datasource-dependencies datasource='federated.sales'>"
    "<column caption='Region' datatype='string' name='[Region]' role='dimension' "
    "type='nominal' /><column-instance column='[Region]' derivation='None' "
    "name='[none:Region:nk]' pivot='key' type='nominal' />"
    "</datasource-dependencies>"
    f"<filter class='categorical' column='{_REGION_KEY}'>"
    "<groupfilter function='member' level='[none:Region:nk]' "
    "member='&quot;East&quot;' /></filter></shared-view></shared-views>"
)


def _on_action(caption: str, place: str) -> tuple[str, str, str, str]:
    return "use", "action", caption, place


WORKBOOK_PLACES: list[_Place] = [
    _Place(
        "dashboard_text",
        _on_dash(
            _zone(
                "6",
                "text",
                body=f"<formatted-text><run>&lt;{_PARAMETER}&gt;</run></formatted-text>",
            )
        ),
        _THRESHOLD,
        ("use", "dashboard", "Dash", "text"),
    ),
    _Place(
        "filter_card",
        _on_dash(_FILTER_CARD),
        _REGION,
        ("use", "dashboard", "Dash", "filter card"),
    ),
    _Place(
        "parameter_control",
        _on_dash(_zone("6", "paramctrl", f"param='{_PARAMETER}'")),
        _THRESHOLD,
        ("use", "dashboard", "Dash", "parameter control"),
    ),
    _Place(
        "parameter_control_phone",
        _on_phone(_zone("6", "paramctrl", f"param='{_PARAMETER}'")),
        _THRESHOLD,
        ("use", "dashboard", "Dash", "parameter control in the phone layout"),
    ),
    _Place(
        "filter_card_phone",
        _on_phone(_FILTER_CARD),
        _REGION,
        ("use", "dashboard", "Dash", "filter card in the phone layout"),
    ),
    _Place(
        "story_filter_card",
        lambda text: _replace_once(text, _DASHBOARDS_END, _STORY),
        _REGION,
        ("use", "story", "Story 1", "filter card"),
    ),
    _Place(
        "shared_filter",
        _before_worksheets(_SHARED_FILTER),
        _REGION,
        ("use", "workbook", "", "shared filter"),
    ),
    _Place(
        "filter_action",
        _actions(
            "<action caption='A' name='[Action1]'>"
            f"<activation auto-clear='true' type='on-select' />{_SOURCE}"
            + _link(
                "tsl:Dash?%5Bfederated.sales%5D.%5BRegion%5D~s0="
                "&lt;[federated.sales].[Region]~na&gt;"
            )
            + "<command command='tsc:tsl-filter'>"
            "<param name='field-captions' value='Region' />"
            "<param name='target' value='Dash' /></command></action>"
        ),
        _REGION,
        _on_action("A", "filter action"),
    ),
    _Place(
        "highlight_action",
        _actions(
            "<action caption='H' name='[Action1]'>"
            f"<activation auto-clear='true' type='on-hover' />{_SOURCE}"
            "<command command='tsc:brush'>"
            "<param name='field-captions' value='Region' />"
            "<param name='target' value='Dash' /></command></action>"
        ),
        _REGION,
        _on_action("H", "highlight action"),
    ),
    _Place(
        "url_action_placeholder",
        _actions(
            "<action caption='U' name='[Action1]'>"
            f"<activation type='explicit' />{_SOURCE}"
            + _link("https://example.com/?r=&lt;Region&gt;")
            + "</action>"
        ),
        _REGION,
        _on_action("U", "URL action"),
    ),
    _Place(
        "parameter_action_source_field",
        _actions(
            "<edit-parameter-action caption='P' name='[Action1]'>"
            f"<activation type='on-select' />{_SOURCE}<params>"
            "<param name='source-field' value='[federated.sales].[sum:Amount:qk]' />"
            f"<param name='target-parameter' value='{_PARAMETER}' />"
            "</params></edit-parameter-action>"
        ),
        _AMOUNT,
        _on_action("P", "parameter action"),
    ),
    _Place(
        "parameter_action_target_parameter",
        _actions(
            "<edit-parameter-action caption='P' name='[Action1]'>"
            f"<activation type='on-select' />{_SOURCE}<params>"
            "<param name='source-field' value='[federated.sales].[sum:Amount:qk]' />"
            f"<param name='target-parameter' value='{_PARAMETER}' />"
            "</params></edit-parameter-action>"
        ),
        _THRESHOLD,
        _on_action("P", "parameter action"),
    ),
    _Place(
        "set_action",
        _edits(
            _with_region_set,
            _actions(
                "<edit-group-action caption='S' name='[Action1]'>"
                f"<activation type='on-select' />{_SOURCE}<params>"
                "<param name='target-group' value='[federated.sales].[Region Set]' />"
                "</params></edit-group-action>"
            ),
        ),
        _REGION_SET,
        _on_action("S", "set action"),
    ),
]


@pytest.mark.parametrize("case", WORKBOOK_PLACES, ids=lambda c: c.id)
def test_workbook_place_is_found(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    case: _Place,
) -> None:
    _check_place(write_twb, schema_errors, case)


_STORY_POINT_VALUES = (
    "    </dashboard>\n"
    "    <dashboard name='Story' type='storyboard'>"
    "<size maxheight='964' maxwidth='1016' minheight='964' minwidth='1016' "
    "sizing-mode='fixed' /><datasources /><zones>"
    "<zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>"
    "<flipboard active-id='1' show-nav-arrows='true'><story-points>"
    "<story-point captured-sheet='Sheet 1' id='1'><currentDeltas>"
    "<worksheet name='Sheet 1'>"
    f"<filter class='categorical' column='{_REGION_KEY}'>"
    "<groupfilter expression='SUM([Amount]) &gt; 100' function='filter'>"
    "<groupfilter function='level-members' level='[none:Region:nk]' />"
    "</groupfilter></filter></worksheet>"
    "<datasource name='Parameters'>"
    f"<column name='{_PARAMETER}' value='10' /></datasource>"
    "</currentDeltas></story-point></story-points></flipboard></zone></zones>"
    "<simple-id uuid='{0B6A3E1C-6E2A-4C1F-9D43-2D8E5B7A9C10}' />\n"
    "    </dashboard>\n  </dashboards>"
)


def _story_uses(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
    field: tuple[str, str],
) -> list[tuple[str, str, str, str]]:
    """Return the story's uses of a field in a workbook with story point values."""
    path = write_twb(_replace_once(BASE_TWB, _DASHBOARDS_END, _STORY_POINT_VALUES))
    root = _parse_workbook(str(path)).getroot()
    assert schema_errors(path) == []
    ds = root.find(f"./datasources/datasource[@name='{field[0]}']")
    assert ds is not None
    elem = next(f.elem for f in _all_fields(ds) if f.name == field[1])
    uses = [(u.role, u.kind, u.name, u.place) for u in _find_uses(root, ds, elem)]
    return [use for use in uses if use[1] == "story"]


def test_story_point_parameter_value_is_a_story_point_value(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    story = _story_uses(write_twb, schema_errors, _THRESHOLD)
    assert story == [("use", "story", "Story", "story point value")]


def test_story_point_filter_condition_is_no_condition(
    write_twb: Callable[[str], Path],
    schema_errors: Callable[[Path], list[str]],
) -> None:
    story = _story_uses(write_twb, schema_errors, _AMOUNT)
    assert all(use == ("use", "story", "Story", "story point value") for use in story)


def test_condition_in_a_story_point_keeps_its_place() -> None:
    """A filter saved in a story point is a story point value, not a condition."""
    view = etree.fromstring(
        "<currentDeltas><worksheet name='S'><filter column='[x].[none:R:nk]'>"
        "<groupfilter expression='SUM([Amount]) &gt; 100' function='filter' />"
        "</filter></worksheet></currentDeltas>"
    )
    groupfilter = view.find(".//groupfilter")
    assert groupfilter is not None
    ctx = _Ctx(kind="story", name="Story", place="story point value")
    assert _Scanner._attr_place(groupfilter, ctx, "expression") == (
        "story point value",
        "use",
    )
    filter_ctx = _Ctx(kind="sheet", name="S", place="filter")
    assert _Scanner._attr_place(groupfilter, filter_ctx, "expression") == (
        "condition",
        "use",
    )
