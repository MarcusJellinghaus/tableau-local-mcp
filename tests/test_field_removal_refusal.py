"""The refusal to remove a field, parameter or set that a place still uses."""

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from removal_samples import (
    AMOUNT_BIN,
    CONDITION_SET,
    DASHBOARDS_END,
    DATE_TABLE_CALC,
    HIDDEN_NET,
    IN_SET,
    MANUAL_SET,
    NET,
    NET_BIN,
    NET_CONDITION,
    NET_FILTER,
    NET_INSTANCE,
    NET_SEARCH,
    NET_TOP_N,
    PARAMETER_CONTROL,
    PARAMETERS,
    REGION_GROUP,
    REGION_PICK,
    REGION_SET_INSTANCE,
    SHEET_1_ROWS,
    SPARE,
    SPARE_DEFAULT_SORT,
    SPARE_FOLDER,
    SUM_NET,
    Edit,
    book,
    calc,
    datasource,
    datasource_actions,
    edits,
    field,
    highlight,
    in_parameters,
    in_sales,
    in_sheet_1,
    in_sheet_1_deps,
    net_left_on_pane,
    net_on_pages,
    net_on_rows,
    net_on_sheets,
    on_phone,
    replace_once,
    threshold_in_story,
    with_net,
    with_targets,
    without_sheet_2,
    workbook_actions,
)

from tableau_local_mcp import field_removal
from tableau_local_mcp.field_removal import _refuse_if_used
from tableau_local_mcp.field_uses import _Use

_NO_TOOL = "no tool can change it"
_ADD_NEW = (
    "Add a new one under another name, change the formulas with "
    "modify_calculated_field, then remove the old one."
)
_FIXED_VALUE = (
    "Replace it in the formulas with a fixed value through "
    "modify_calculated_field, or remove the fields that use it."
)
_LEGEND_SENTENCE = "Remove a legend with remove_dashboard_item."

# Net on the colour of Sheet 1, and a colour legend of Sheet 1 that shows it
net_on_color = edits(
    with_net,
    in_sheet_1_deps(NET_INSTANCE),
    in_sheet_1(
        "<color column='[federated.sales].[none:Region:nk]' />",
        f"<color column='{SUM_NET}' />",
    ),
)
NET_LEGEND = (
    "<zone h='10000' id='6' name='Sheet 1' pane-specification-id='0' "
    f"param='{SUM_NET}' type-v2='color' w='20000' x='80000' y='0' />"
)
SHEET_ZONE = "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />"
legend_on_dash = replace_once(SHEET_ZONE, SHEET_ZONE + NET_LEGEND)
legend_in_story = replace_once(
    DASHBOARDS_END,
    f"<dashboard name='Story' type='storyboard'><zones>{NET_LEGEND}</zones>"
    f"</dashboard>{DASHBOARDS_END}",
)


def _refusal(
    *steps: Edit, name: str = "[Net]", ds_name: str = "federated.sales"
) -> str:
    """Return the error that refuses to remove a field of a workbook built by ``steps``."""
    root = book(*steps)
    ds = datasource(root, ds_name)
    with pytest.raises(ToolFailure) as info:
        _refuse_if_used(root, ds, field(root, name, ds_name))
    return str(info.value)


def _uses(
    *steps: Edit, name: str = "[Net]", ds_name: str = "federated.sales"
) -> list[_Use]:
    """Return the uses of a field the check lets through."""
    root = book(*steps)
    return _refuse_if_used(root, datasource(root, ds_name), field(root, name, ds_name))


def test_calculated_field_on_rows_is_refused() -> None:
    text = _refusal(net_on_rows)
    assert text.startswith(
        "Can't remove 'Net': first remove it from sheet 'Sheet 1' (rows)."
    )
    assert "To change only the formula, use modify_calculated_field." in text
    assert _NO_TOOL not in text


def test_uses_are_named_and_grouped_by_kind() -> None:
    text = _refusal(
        net_on_rows,
        in_sales(NET_BIN),
        in_sales(NET_FILTER),
        in_sales(calc("Net 2", "[Net 2]", "[Net] * 2")),
    )
    head = text.splitlines()[0]
    assert head == (
        "Can't remove 'Net': first remove it from bin 'Net (bin)', "
        "datasource 'Sales' (filter), formula 'Net 2' and sheet 'Sheet 1' (rows)."
    )
    assert "Removing the sheet also works." in text


def test_calculated_field_on_every_sheet_gets_no_remove_the_sheet_note() -> None:
    text = _refusal(net_on_rows, without_sheet_2)
    assert text.splitlines() == [
        "Can't remove 'Net': first remove it from sheet 'Sheet 1' (rows).",
        "To change only the formula, use modify_calculated_field.",
    ]


def test_set_on_the_only_sheet_gets_no_remove_the_sheet_note() -> None:
    text = _refusal(
        in_sales(MANUAL_SET),
        in_sheet_1_deps(REGION_SET_INSTANCE),
        in_sheet_1(SHEET_1_ROWS, "<rows>[federated.sales].[io:Region Set:nk]</rows>"),
        without_sheet_2,
        name="[Region Set]",
    )
    assert text.splitlines() == [
        "Can't remove 'Region Set': first remove it from sheet 'Sheet 1' (rows).",
        "To change the set in place, use modify_set.",
    ]


def test_parameter_used_only_by_a_formula_gets_the_fixed_value_hint() -> None:
    text = _refusal(with_net, name="[Parameter 1]", ds_name=PARAMETERS)
    assert text.splitlines() == [
        "Can't remove 'Threshold': first remove it from formula 'Net'.",
        _FIXED_VALUE,
    ]


@pytest.mark.parametrize(
    ("group", "named"),
    [
        pytest.param(MANUAL_SET, True, id="manual"),
        pytest.param(CONDITION_SET, False, id="condition"),
    ],
)
def test_set_used_by_a_formula_names_modify_set_unless_condition(
    group: str, named: bool
) -> None:
    text = _refusal(in_sales(group), in_sales(IN_SET), name="[Region Set]")
    assert text.startswith(
        "Can't remove 'Region Set': first remove it from formula 'In Set'."
    )
    assert ("modify_set" in text) is named
    assert _ADD_NEW not in text


@pytest.mark.parametrize(
    ("xml", "name", "caption", "hint"),
    [
        pytest.param(
            REGION_GROUP,
            "[Region (group)]",
            "Region (group)",
            "To change the group in place, use modify_group.",
            id="group",
        ),
        pytest.param(
            AMOUNT_BIN,
            "[Amount (bin)]",
            "Amount (bin)",
            "To change the bin size, use modify_field(bin_size=…).",
            id="bin",
        ),
    ],
)
def test_group_and_bin_used_by_a_formula_get_a_hint(
    xml: str, name: str, caption: str, hint: str
) -> None:
    user = calc("User", "[User]", f"COUNTD({name})")
    text = _refusal(in_sales(xml), in_sales(user), name=name)
    assert text.splitlines() == [
        f"Can't remove '{caption}': first remove it from formula 'User'.",
        hint,
    ]


def test_group_on_a_sheet_gets_no_hint() -> None:
    instance = (
        "<column-instance column='[Region (group)]' derivation='None' "
        "name='[none:Region (group):nk]' pivot='key' type='nominal' />"
    )
    text = _refusal(
        in_sales(REGION_GROUP),
        in_sheet_1_deps(instance),
        in_sheet_1(
            SHEET_1_ROWS, "<rows>[federated.sales].[none:Region (group):nk]</rows>"
        ),
        name="[Region (group)]",
    )
    assert text.splitlines() == [
        "Can't remove 'Region (group)': first remove it from sheet 'Sheet 1' (rows).",
        "Removing the sheet also works.",
    ]


@pytest.mark.parametrize(
    "steps",
    [
        pytest.param((in_sales(SPARE),), id="unused"),
        pytest.param(
            (in_sales(SPARE), in_sales(SPARE_FOLDER), in_sales(SPARE_DEFAULT_SORT)),
            id="describes-and-organised-in",
        ),
    ],
)
def test_unused_or_only_described_is_not_refused(steps: tuple[Edit, ...]) -> None:
    uses = _uses(*steps, name="[Spare]")
    assert all(u.role != "use" for u in uses)
    if len(steps) > 1:
        roles = {(u.role, u.place) for u in uses}
        assert roles == {("organised in", "folder"), ("describes", "default sort")}


def test_indirect_uses_are_not_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    indirect = _Use("use", "sheet", "Sheet 1", "rows", direct=False, via="Net 2")
    monkeypatch.setattr(field_removal, "_find_uses", lambda *_: [indirect])
    assert _uses(with_net) == [indirect]


def test_story_point_value_is_not_refused() -> None:
    uses = _uses(threshold_in_story, name="[Parameter 1]", ds_name=PARAMETERS)
    assert [(u.kind, u.name, u.place) for u in uses] == [
        ("dashboard", "Story", "story point value")
    ]


@pytest.mark.parametrize(
    ("xml", "place"),
    [
        pytest.param(NET_CONDITION, "condition", id="condition"),
        pytest.param(NET_TOP_N, "Top N", id="top-n"),
    ],
)
def test_datasource_filter_with_condition_or_top_n_is_changeable(
    xml: str, place: str
) -> None:
    text = _refusal(with_net, in_sales(xml))
    assert f"datasource 'Sales' ({place})" in text.splitlines()[0]
    assert _NO_TOOL not in text


def test_hidden_field_in_use_is_refused() -> None:
    text = _refusal(
        in_sales(HIDDEN_NET),
        in_sheet_1_deps(NET_INSTANCE),
        in_sheet_1(SHEET_1_ROWS, f"<rows>{SUM_NET}</rows>"),
    )
    assert "sheet 'Sheet 1' (rows)" in text


@pytest.mark.parametrize(
    ("steps", "name", "ds_name", "line"),
    [
        pytest.param(
            (net_on_pages,),
            "[Net]",
            "federated.sales",
            "Sheet 'Sheet 1' (pages): no tool can change it. Removing the sheet also works.",
            id="pages",
        ),
        pytest.param(
            (net_left_on_pane,),
            "[Net]",
            "federated.sales",
            "Sheet 'Sheet 1' (other: pane): no tool can change it. "
            "Removing the sheet also works.",
            id="combo-chart-leftover",
        ),
        pytest.param(
            (with_net, datasource_actions(NET_SEARCH)),
            "[Net]",
            "federated.sales",
            "Action 'Search' (other: action): no tool can change it.",
            id="datasource-action",
        ),
        pytest.param(
            (on_phone(PARAMETER_CONTROL),),
            "[Parameter 1]",
            PARAMETERS,
            "Dashboard 'Dash' (parameter control in the phone layout): "
            "no tool can change it.",
            id="phone-layout-control",
        ),
    ],
)
def test_place_no_tool_can_change(
    steps: tuple[Edit, ...], name: str, ds_name: str, line: str
) -> None:
    lines = _refusal(*steps, name=name, ds_name=ds_name).splitlines()
    assert lines[0].endswith(": it is still used."), lines
    assert lines[1] == line


def test_legend_on_a_dashboard_is_changeable_and_gets_the_legend_sentence() -> None:
    text = _refusal(net_on_color, legend_on_dash)
    head, notes = text.splitlines()[:2]
    assert head.startswith("Can't remove 'Net': first remove it from "), head
    assert "sheet 'Sheet 1' (color)" in head
    assert "dashboard 'Dash' (color legend)" in head
    assert notes == f"Removing the sheet also works. {_LEGEND_SENTENCE}"
    assert _NO_TOOL not in text


@pytest.mark.parametrize(
    ("place", "item"),
    [
        pytest.param(
            on_phone(NET_LEGEND),
            "Dashboard 'Dash' (color legend in the phone layout)",
            id="phone-layout",
        ),
        pytest.param(legend_in_story, "Story 'Story' (color legend)", id="story"),
    ],
)
def test_legend_in_a_phone_layout_or_story_no_tool_can_change(
    place: Edit, item: str
) -> None:
    text = _refusal(net_on_color, place)
    assert f"{item}: {_NO_TOOL}." in text.splitlines()[1]
    assert _LEGEND_SENTENCE not in text


def test_no_legend_gets_no_legend_sentence() -> None:
    text = _refusal(net_on_color)
    assert text.splitlines()[0] == (
        "Can't remove 'Net': first remove it from sheet 'Sheet 1' (color)."
    )
    assert _LEGEND_SENTENCE not in text


@pytest.mark.parametrize(
    ("steps", "name", "ds_name", "item"),
    [
        pytest.param(
            (in_sheet_1_deps(DATE_TABLE_CALC),),
            "[Order Date]",
            "federated.sales",
            "sheet 'Sheet 1' (table calculation)",
            id="table-calculation",
        ),
        pytest.param(
            (in_parameters(REGION_PICK),),
            "[Region]",
            "federated.sales",
            "parameter 'Region Pick'",
            id="parameter-values",
        ),
    ],
)
def test_table_calculation_and_bound_parameter_are_changeable(
    steps: tuple[Edit, ...], name: str, ds_name: str, item: str
) -> None:
    text = _refusal(*steps, name=name, ds_name=ds_name)
    assert item in text.splitlines()[0]
    assert _NO_TOOL not in text


def test_workbook_action_is_changeable_unless_a_datasource_action_shares_its_caption() -> (
    None
):
    action = workbook_actions(highlight("H", "Net"))
    alone = _refusal(with_net, action)
    assert alone.splitlines() == [
        "Can't remove 'Net': first remove it from action 'H' (highlight action).",
        "To change only the formula, use modify_calculated_field.",
    ]
    shared = _refusal(with_net, action, datasource_actions(highlight("H", "Net")))
    assert shared.splitlines()[1] == (
        "Action 'H' (highlight action): no tool can change it."
    )


def test_more_than_ten_names_are_cut() -> None:
    text = _refusal(net_on_sheets(12))
    head = text.splitlines()[0]
    assert head.count("sheet 'S") == 10
    assert "sheet 'S10' (rows) and 2 more sheets." in head
    assert "sheet 'S11'" not in text
    assert "See every use with list_field_dependencies." in text


def test_hundred_uses_stay_short() -> None:
    assert len(_refusal(net_on_sheets(100))) < 600


def test_same_caption_in_another_datasource_is_no_use() -> None:
    assert _uses(net_on_rows, with_targets, ds_name="federated.targets") == []


def test_highlight_action_naming_the_caption_counts_in_every_datasource() -> None:
    text = _refusal(
        net_on_rows,
        with_targets,
        workbook_actions(highlight("H", "Net")),
        ds_name="federated.targets",
    )
    assert text.splitlines()[0] == (
        "Can't remove 'Net': first remove it from action 'H' (highlight action)."
    )


def test_two_fields_with_one_internal_name_are_a_tool_failure() -> None:
    root = book(in_sales(NET + NET))
    ds = datasource(root)
    second = ds.findall("column[@name='[Net]']")[1]
    with pytest.raises(ToolFailure) as info:
        _refuse_if_used(root, ds, second)
    assert str(info.value) == (
        "Datasource 'Sales' holds two fields named [Net]; "
        "remove or rename one in Tableau first."
    )
