"""Schema cases of the tools that add text to a worksheet's panes: tooltips."""

from collections.abc import Callable

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import tooltips

_TOOLTIP_LINES = [
    {
        "segments": [
            {"text": "Region: ", "bold": True, "fontcolor": "#787878", "fontsize": "9"},
            {"text": "<Region>", "fontname": "Tableau Bold", "fontsize": 9},
        ]
    },
    {"segments": [{"text": "Amount: "}, {"text": "<Amount>", "bold": True}]},
]

_SHEET_PANE = "//worksheet[@name='{}']/table/panes/pane"


def _label_and_style_in_sheet_2(twb: str) -> str:
    """Return the base workbook whose "Sheet 2" pane ends in <customized-label><style>."""
    assert twb.count("<encodings />") == 1
    return twb.replace(
        "<encodings />",
        "<encodings /><customized-label><formatted-text><run>&lt;[federated.sales]."
        "[sum:Amount:qk]&gt;</run></formatted-text></customized-label><style />",
    )


def _empty_panes_of_sheet_2(twb: str) -> str:
    """Return the base workbook with the <panes> of "Sheet 2" emptied."""
    start = twb.index("<panes>", twb.index("<worksheet name='Sheet 2'>"))
    end = twb.index("</panes>", start) + len("</panes>")
    return twb[:start] + "<panes />" + twb[end:]


def _set_tooltip(
    case_id: str,
    sheet: str,
    xpath: str,
    prepare: Callable[[str], str] | None = None,
) -> Case:
    """Return a case of tableau_set_tooltip with ``_TOOLTIP_LINES`` on ``sheet``."""
    return Case(
        f"set_tooltip-{case_id}",
        tooltips.tableau_set_tooltip,
        tooltips.SetTooltipInput,
        {"worksheet_name": sheet, "tooltip_lines": _TOOLTIP_LINES},
        xpath=xpath,
        prepare=prepare,
    )


CASES = [
    _set_tooltip(
        "sheet",
        "Sheet 1",
        _SHEET_PANE.format("Sheet 1") + "/customized-tooltip/formatted-text"
        "/run[@fontcolor='#787878'][@fontsize='9'][@bold='true']",
    ),
    _set_tooltip(
        "before_label_and_style",
        "Sheet 2",
        _SHEET_PANE.format("Sheet 2")
        + "/customized-tooltip[following-sibling::customized-label]"
        "[following-sibling::style]",
        prepare=_label_and_style_in_sheet_2,
    ),
    _set_tooltip(
        "empty_panes",
        "Sheet 2",
        "//worksheet[@name='Sheet 2']/table/panes[count(pane)=1]"
        "/pane[mark][customized-tooltip]",
        prepare=_empty_panes_of_sheet_2,
    ),
]
