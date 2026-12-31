"""Reply cases of the formatting, reference line, annotation and totals tools."""

import re

from schema_cases.schema_case import Call, ReplyCase

from tableau_local_mcp.tools import annotations, formatting

_REFLINE_AMOUNT: Call = (
    annotations.tableau_add_reference_line,
    annotations.AddReferenceLineInput,
    {"worksheet_name": "Sheet 1", "axis_field": "Amount"},
)

_ANNOTATION_PEAK: Call = (
    annotations.tableau_add_annotation,
    annotations.AddAnnotationInput,
    {
        "worksheet_name": "Sheet 1",
        "text": "Peak",
        "rows_position": ["East"],
        "cols_position": [100, 200],
    },
)

_BOTH_TOTALS: Call = (
    annotations.tableau_add_totals,
    annotations.AddTotalsInput,
    {"worksheet_name": "Sheet 1", "row_totals": True, "col_totals": True},
)


def _remove_refline_of_reply(reply: str) -> Call:
    """Return a call that removes the reference line the reply names from Sheet 1."""
    match = re.search(r"\b(refline\d+)\b", reply)
    assert match, reply
    return (
        annotations.tableau_remove_reference_line,
        annotations.RemoveReferenceLineInput,
        {"worksheet_name": "Sheet 1", "refline_id": match[1]},
    )


REPLY_CASES_FORMAT = [
    ReplyCase(
        "format_field-short",
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        expect=("Set format of 'Amount'.",),
        absent=("$#,##0", "Sales", "saved"),
    ),
    ReplyCase(
        "set_axis-field",
        formatting.tableau_set_axis,
        formatting.SetAxisInput,
        {
            "worksheet_name": "Sheet 1",
            "field_name": "Amount",
            "fixed_range_min": 0,
            "fixed_range_max": 100,
        },
        expect=("Set axis of 'Amount' on 'Sheet 1'.",),
        absent=("100", "Range"),
    ),
    ReplyCase(
        "set_axis-all_axes",
        formatting.tableau_set_axis,
        formatting.SetAxisInput,
        {"worksheet_name": "Sheet 1", "hide_gridlines": True},
        expect=("Set axes on 'Sheet 1'.",),
    ),
    ReplyCase(
        "set_worksheet_format-short",
        formatting.tableau_set_worksheet_format,
        formatting.SetWorksheetFormatInput,
        {"worksheet_name": "Sheet 1", "font_name": "Arial", "font_color": "#333333"},
        expect=("Set format of 'Sheet 1'.",),
        absent=("Arial", "#333333"),
    ),
    ReplyCase(
        "set_worksheet_format-background",
        formatting.tableau_set_worksheet_format,
        formatting.SetWorksheetFormatInput,
        {"worksheet_name": "Sheet 1", "background_color": "#0B0D17"},
        xpath=(
            "//worksheet[@name='Sheet 1']/table/style"
            "[not(style-rule[@element='worksheet'])]"
            "/style-rule[@element='table']"
            "/format[@attr='background-color'][@value='#0B0D17']"
        ),
        expect=("Set format of 'Sheet 1'.",),
        absent=("#0B0D17", "table"),
    ),
    ReplyCase(
        "add_reference_line-id",
        *_REFLINE_AMOUNT,
        setup=(_REFLINE_AMOUNT,),
        expect=("Added refline1 on 'Sheet 1'.",),
        absent=("average", "per-table"),
        then=_remove_refline_of_reply,
    ),
    ReplyCase(
        "remove_reference_line-count",
        annotations.tableau_remove_reference_line,
        annotations.RemoveReferenceLineInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        setup=(_REFLINE_AMOUNT, _REFLINE_AMOUNT),
        expect=("Removed 2 reference lines from 'Sheet 1'.",),
    ),
    ReplyCase(
        "add_annotation-short",
        *_ANNOTATION_PEAK,
        expect=(
            "Added annotation on 'Sheet 1'. "
            "It shows only where those values are on the sheet.",
        ),
        absent=("Peak", "area"),
    ),
    ReplyCase(
        "remove_annotation-count",
        annotations.tableau_remove_annotation,
        annotations.RemoveAnnotationInput,
        {"worksheet_name": "Sheet 1", "remove_all": True},
        setup=(_ANNOTATION_PEAK, _ANNOTATION_PEAK),
        expect=("Removed 2 annotations from 'Sheet 1'.",),
    ),
    ReplyCase(
        "remove_annotation-one",
        annotations.tableau_remove_annotation,
        annotations.RemoveAnnotationInput,
        {"worksheet_name": "Sheet 1", "text_match": "peak"},
        setup=(_ANNOTATION_PEAK,),
        expect=("Removed 1 annotation from 'Sheet 1'.",),
    ),
    ReplyCase(
        "add_totals-rows_on",
        annotations.tableau_add_totals,
        annotations.AddTotalsInput,
        {"worksheet_name": "Sheet 1", "row_totals": True},
        expect=("Grand totals on 'Sheet 1': rows on.",),
    ),
    ReplyCase(
        "add_totals-both_on",
        *_BOTH_TOTALS,
        expect=("Grand totals on 'Sheet 1': rows on, columns on.",),
    ),
    ReplyCase(
        "add_totals-only_removes",
        annotations.tableau_add_totals,
        annotations.AddTotalsInput,
        {"worksheet_name": "Sheet 1", "row_totals": False, "col_totals": False},
        setup=(_BOTH_TOTALS,),
        expect=("Grand totals on 'Sheet 1': rows off, columns off.",),
        absent=("added", "Added"),
    ),
    ReplyCase(
        "add_totals-no_change",
        annotations.tableau_add_totals,
        annotations.AddTotalsInput,
        {"worksheet_name": "Sheet 1", "row_totals": False, "col_totals": False},
        expect=("No change: 'Sheet 1' has no grand totals.",),
    ),
]
