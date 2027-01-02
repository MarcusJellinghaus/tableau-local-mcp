"""Schema cases of the tools that add to a worksheet's panes: tooltips, reference lines."""

from collections.abc import Callable

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import annotations, tooltips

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


def _subtotals_and_mark_labels_in_sheet_1(twb: str) -> str:
    """Return the base workbook whose "Sheet 1" table ends in <subtotals><mark-labels>."""
    cols = "<cols>[federated.sales].[sum:Amount:qk]</cols>"
    at = twb.index(cols, twb.index("<worksheet name='Sheet 1'>")) + len(cols)
    return (
        twb[:at]
        + "<subtotals><column>[federated.sales].[none:Region:nk]</column></subtotals>"
        "<mark-labels><mark-label id='0'><tuple-reference><tuple-descriptor>"
        "<pane-descriptor><x-fields /><y-fields /></pane-descriptor><columns />"
        "</tuple-descriptor><tuple /></tuple-reference></mark-label></mark-labels>"
        + twb[at:]
    )


_ADD_ANNOTATION = {
    "worksheet_name": "Sheet 1",
    "text": "Peak",
    "font_size": "10",
    "font_color": "#333333",
    "rows_position": ["East"],
    "columns_position": [100, 200],
}


def _modify_tooltip(
    case_id: str,
    sheet: str,
    xpath: str,
    prepare: Callable[[str], str] | None = None,
) -> Case:
    """Return a case of modify_tooltip with ``_TOOLTIP_LINES`` on ``sheet``."""
    return Case(
        f"modify_tooltip-{case_id}",
        tooltips.modify_tooltip,
        tooltips.ModifyTooltipInput,
        {"worksheet_name": sheet, "tooltip_lines": _TOOLTIP_LINES},
        xpath=xpath,
        prepare=prepare,
    )


CASES = [
    _modify_tooltip(
        "sheet",
        "Sheet 1",
        _SHEET_PANE.format("Sheet 1") + "/customized-tooltip/formatted-text"
        "/run[@fontcolor='#787878'][@fontsize='9'][@bold='true']",
    ),
    _modify_tooltip(
        "before_label_and_style",
        "Sheet 2",
        _SHEET_PANE.format("Sheet 2")
        + "/customized-tooltip[following-sibling::customized-label]"
        "[following-sibling::style]",
        prepare=_label_and_style_in_sheet_2,
    ),
    _modify_tooltip(
        "empty_panes",
        "Sheet 2",
        "//worksheet[@name='Sheet 2']/table/panes[count(pane)=1]"
        "/pane[mark][customized-tooltip]",
        prepare=_empty_panes_of_sheet_2,
    ),
    Case(
        "add_reference_line-per_pane_value_colours",
        annotations.add_reference_line,
        annotations.AddReferenceLineInput,
        {
            "worksheet_name": "Sheet 1",
            "axis_field": "Amount",
            "scope": "per-pane",
            "label_type": "value",
            "line_color": "#FF0000",
            "fill_above": "#00000000",
            "fill_below": "#0000FF",
        },
        xpath=(
            _SHEET_PANE.format("Sheet 1")
            + "/reference-line[@id='refline0'][@scope='per-pane'][@label-type='value']"
            "/ancestor::table/style/style-rule[@element='refline']"
            "[format[@attr='stroke-color'][@id='refline0'][@value='#FF0000']]"
            "[format[@attr='fill-above'][@id='refline0'][@value='#00000000']]"
            "[format[@attr='fill-below'][@id='refline0'][@value='#0000FF']]"
        ),
    ),
    Case(
        "remove_reference_line-by_id",
        annotations.remove_reference_line,
        annotations.RemoveReferenceLineInput,
        {"worksheet_name": "Sheet 1", "reference_line_id": "refline0"},
        xpath=(
            "//worksheet[@name='Sheet 1'][not(.//reference-line)]"
            "[not(.//style-rule[@element='refline']/format)]"
        ),
        setup=(
            (
                annotations.add_reference_line,
                annotations.AddReferenceLineInput,
                {
                    "worksheet_name": "Sheet 1",
                    "axis_field": "Amount",
                    "line_color": "#FF0000",
                },
            ),
        ),
    ),
    Case(
        "add_annotation-area_font",
        annotations.add_annotation,
        annotations.AddAnnotationInput,
        _ADD_ANNOTATION,
        xpath=(
            "//worksheet[@name='Sheet 1']/table/annotations"
            "/annotation[@class='area'][@id='0'][not(@x)][not(@y)]"
            "[formatted-text/run[@fontsize='10'][@fontcolor='#333333'][.='Peak']]"
            "[top-left/visual-coordinate/y-coord[@cell-offset='0']/node-reference"
            "[fields/field='[federated.sales].[none:Region:nk]']"
            "[multibucket/bucket='\"East\"']]"
            "[top-left/visual-coordinate/x-coord[@axis-value='100.0']/node-reference"
            "[axis='[federated.sales].[sum:Amount:qk]']]"
            "[bottom-right/visual-coordinate/x-coord[@axis-value='200.0']]"
            "[text[@x='0.5'][@y='0.5']]"
        ),
    ),
    Case(
        "add_annotation-after_subtotals_and_mark_labels",
        annotations.add_annotation,
        annotations.AddAnnotationInput,
        {**_ADD_ANNOTATION, "x": 0.2, "y": 0.8},
        xpath=(
            "//worksheet[@name='Sheet 1']/table/annotations"
            "[preceding-sibling::subtotals][preceding-sibling::mark-labels]"
            "/annotation/text[@x='0.2'][@y='0.8']"
        ),
        prepare=_subtotals_and_mark_labels_in_sheet_1,
    ),
    Case(
        "add_totals-row",
        annotations.add_totals,
        annotations.AddTotalsInput,
        {"worksheet_name": "Sheet 1", "row_grand_totals": True},
        xpath="//worksheet[@name='Sheet 1']/table/cols[@total='true']",
    ),
    Case(
        "add_totals-col",
        annotations.add_totals,
        annotations.AddTotalsInput,
        {"worksheet_name": "Sheet 1", "column_grand_totals": True},
        xpath="//worksheet[@name='Sheet 1']/table/rows[@total='true']",
    ),
    Case(
        "add_totals-both_false",
        annotations.add_totals,
        annotations.AddTotalsInput,
        {
            "worksheet_name": "Sheet 1",
            "row_grand_totals": False,
            "column_grand_totals": False,
        },
        xpath=(
            "//worksheet[@name='Sheet 1']/table[rows][cols]"
            "[not(rows/@total)][not(cols/@total)][not(subtotals)]"
        ),
        setup=(
            (
                annotations.add_totals,
                annotations.AddTotalsInput,
                {
                    "worksheet_name": "Sheet 1",
                    "row_grand_totals": True,
                    "column_grand_totals": True,
                },
            ),
        ),
    ),
    Case(
        "remove_annotation-only",
        annotations.remove_annotation,
        annotations.RemoveAnnotationInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        xpath="not(//worksheet[@name='Sheet 1']//annotations)",
        setup=(
            (
                annotations.add_annotation,
                annotations.AddAnnotationInput,
                _ADD_ANNOTATION,
            ),
        ),
    ),
]
