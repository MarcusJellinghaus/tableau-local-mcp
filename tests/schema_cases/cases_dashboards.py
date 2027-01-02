"""Schema cases of the tools that change dashboards, their zones and actions."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import (
    actions,
    dashboard_item_modify,
    dashboard_items,
    dashboard_layout,
    dashboards,
    filters_worksheet,
    parameters,
)

_DASH = "//dashboards/dashboard[@name='Dash']"

_ADD_ITEM = (
    dashboard_items.add_dashboard_item,
    dashboard_items.AddDashboardItemInput,
)

_SHEET_2_ON_DASH = (
    *_ADD_ITEM,
    {"dashboard_name": "Dash", "item_type": "worksheet", "worksheet_name": "Sheet 2"},
)

_REGION_FILTER = (
    filters_worksheet.add_worksheet_filter,
    filters_worksheet.AddWorksheetFilterInput,
    {"worksheet_name": "Sheet 1", "field_name": "Region", "values": ["East"]},
)

_REMOVE_ITEM = (
    dashboard_items.remove_dashboard_item,
    dashboard_items.RemoveDashboardItemInput,
)

# Dash has a title zone (id 4); a new title needs it gone
_NO_TITLE_ZONE = (*_REMOVE_ITEM, {"dashboard_name": "Dash", "item_id": "4"})

_FILTER_ACTION = (
    actions.add_action,
    actions.AddActionInput,
    {
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "filter",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
    },
)

_REGION_PARAMETER = (
    parameters.add_parameter,
    parameters.AddParameterInput,
    {
        "parameter_name": "p Region",
        "data_type": "string",
        "current_value": "West",
        "allowable_values": "all",
    },
)

_CHOOSE_REGION = {
    "dashboard_name": "Dash",
    "action_name": "Choose",
    "action_type": "change-parameter",
    "source_worksheets": ["Sheet 1"],
    "parameter_name": "p Region",
    "field_name": "Region",
}

_BOTH_SHEETS = [{"worksheet_name": "Sheet 1"}, {"worksheet_name": "Sheet 2"}]

_DASHBOARD_CASES = [
    Case(
        "create_dashboard-vertical",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {"dashboard_name": "D2", "worksheets": _BOTH_SHEETS, "title": "Overview"},
        xpath=(
            "//dashboard[@name='D2'][layout-options/title]/zones/zone"
            "/zone[@param='vert']/zone[@type-v2='title']/following-sibling::zone"
            "[@param='vert'][@layout-strategy-id='distribute-evenly']"
            "/zone[@name='Sheet 2']"
        ),
    ),
    Case(
        "create_dashboard-horizontal",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {"dashboard_name": "D2", "worksheets": _BOTH_SHEETS, "layout": "horizontal"},
        xpath=(
            "//dashboard[@name='D2']/zones/zone/zone[@param='vert']"
            "/zone[@param='horz'][@layout-strategy-id='distribute-evenly']"
            "/zone[@w='50000']"
        ),
    ),
    Case(
        "create_dashboard-custom",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {
            "dashboard_name": "D2",
            "layout": "custom",
            "show_title": False,
            "worksheets": [{"worksheet_name": "Sheet 2", "x": 10, "w": 500}],
        },
        xpath="//dashboard[@name='D2']/zones/zone/zone[@name='Sheet 2'][@x='10']",
    ),
    Case(
        "create_dashboard-empty",
        dashboards.create_dashboard,
        dashboards.CreateDashboardInput,
        {"dashboard_name": "D2"},
        xpath=(
            "/workbook[windows/window[@class='dashboard'][@name='D2']]"
            "//dashboard[@name='D2']/zones/zone/zone[@type-v2='title']"
        ),
    ),
    Case(
        "modify_dashboard-size",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "width": 800},
        xpath=f"{_DASH}/size[@maxwidth='800'][@minwidth='800'][@sizing-mode='fixed']",
    ),
    Case(
        "remove_dashboard_item-zone",
        *_NO_TITLE_ZONE,
        xpath=f"{_DASH}[not(.//zone[@id='4'])]",
    ),
    Case(
        "modify_dashboard-title",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "title": "Sales"},
        xpath=f"{_DASH}/layout-options/title//run[text()='Sales']",
    ),
    Case(
        "modify_dashboard-rename_no_actions",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "new_name": "Board"},
        xpath="/workbook[dashboards/dashboard[@name='Board']]/windows/window[@name='Board']",
    ),
    Case(
        "modify_dashboard-rename_with_action",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "new_name": "Board"},
        xpath=(
            "//actions/action[source[@dashboard='Board']]"
            "/command/param[@name='target'][@value='Board']"
        ),
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
    ),
    Case(
        "remove_dashboard-last",
        dashboards.remove_dashboard,
        dashboards.RemoveDashboardInput,
        {"dashboard_name": "Dash"},
        xpath="/workbook[not(dashboards)][not(windows/window[@name='Dash'])]",
    ),
    Case(
        "remove_dashboard-with_action",
        dashboards.remove_dashboard,
        dashboards.RemoveDashboardInput,
        {"dashboard_name": "Dash"},
        xpath="/workbook[not(dashboards)][not(.//action)]",
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
    ),
]

_OBJECT_CASES = [
    Case(
        "add_dashboard_item-worksheet",
        *_SHEET_2_ON_DASH,
        xpath=(
            f"/workbook[windows/window[@name='Dash']/viewpoints"
            f"/viewpoint[@name='Sheet 2']]{_DASH}/zones/zone[@name='Sheet 2']"
            "[@w='100000'][@h='50000']"
        ),
    ),
    Case(
        "add_dashboard_item-worksheet_in_container",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "worksheet",
            "worksheet_name": "Sheet 2",
            "container_id": "3",
        },
        xpath=(
            f"/workbook[windows/window[@name='Dash']/viewpoints"
            f"/viewpoint[@name='Sheet 2']]{_DASH}//zone[@id='3']/zone[last()]"
            "[@name='Sheet 2']"
        ),
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-text",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "text",
            "text": "Hello",
            "font_size": "14",
            "font_color": "#112233",
        },
        xpath=f"{_DASH}//zone[@type-v2='text']/formatted-text/run[text()='Hello']",
    ),
    Case(
        "add_dashboard_item-title",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "title", "text": "Top"},
        xpath=f"{_DASH}[layout-options/title//run[text()='Top']]//zone[@type-v2='title']",
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-blank_with_background",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "blank",
            "background_color": "#FF0000",
        },
        xpath=(
            f"{_DASH}//zone[@type-v2='empty']/zone-style"
            "/format[@attr='background-color'][@value='#FF0000']"
        ),
    ),
    Case(
        "add_dashboard_item-image",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "image", "url": "logo.png"},
        xpath=f"{_DASH}//zone[@type-v2='bitmap'][@param='logo.png']",
    ),
    Case(
        "add_dashboard_item-web",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "web", "url": "https://example.com"},
        xpath=f"{_DASH}//zone[@type-v2='web'][@url='https://example.com']",
    ),
    Case(
        "add_dashboard_item-blank_in_container",
        *_ADD_ITEM,
        {"dashboard_name": "Dash", "item_type": "blank", "container_id": "3"},
        xpath=f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='empty']",
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-filter",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "filter",
            "worksheet_name": "Sheet 1",
            "field_name": "Region",
        },
        xpath=(
            f"{_DASH}//zone[@type-v2='filter'][@name='Sheet 1']"
            "[@param='[federated.sales].[none:Region:nk]']"
        ),
        setup=(_REGION_FILTER,),
    ),
    Case(
        "add_dashboard_item-filter_in_container",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "filter",
            "worksheet_name": "Sheet 1",
            "field_name": "Region",
            "container_id": "3",
            "h": 10000,
        },
        xpath=(
            f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='filter']"
            "[@name='Sheet 1'][@is-fixed='true']"
        ),
        setup=(_NO_TITLE_ZONE, _REGION_FILTER),
    ),
    Case(
        "add_dashboard_item-parameter",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "parameter",
            "parameter_name": "Threshold",
            "container_id": "3",
            "h": 10000,
        },
        xpath=(
            f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='paramctrl']"
            "[@param='[Parameters].[Parameter 1]'][not(@name)]"
        ),
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-legend",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "legend",
            "worksheet_name": "Sheet 1",
            "mark_property": "color",
        },
        xpath=(
            f"{_DASH}//zone[@type-v2='color'][@name='Sheet 1']"
            "[@pane-specification-id='0'][@param='[federated.sales].[none:Region:nk]']"
        ),
    ),
    Case(
        "add_dashboard_item-legend_in_container",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "legend",
            "worksheet_name": "Sheet 1",
            "mark_property": "color",
            "container_id": "3",
            "h": 10000,
        },
        xpath=(
            f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='color']"
            "[@name='Sheet 1'][@param='[federated.sales].[none:Region:nk]']"
            "[@is-fixed='true']"
        ),
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-horizontal_container",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "horizontal_container",
            "container_id": "3",
        },
        xpath=f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='layout-flow'][@param='horz']",
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "add_dashboard_item-vertical_container",
        *_ADD_ITEM,
        {
            "dashboard_name": "Dash",
            "item_type": "vertical_container",
            "container_id": "3",
        },
        xpath=f"{_DASH}//zone[@id='3']/zone[last()][@type-v2='layout-flow'][@param='vert']",
        setup=(_NO_TITLE_ZONE,),
    ),
    Case(
        "modify_dashboard_item-by_id",
        dashboard_item_modify.modify_dashboard_item,
        dashboard_item_modify.ModifyDashboardItemInput,
        {"dashboard_name": "Dash", "item_id": "5", "h": 50000},
        xpath=f"{_DASH}//zone[@id='5'][@h='50000']",
    ),
    Case(
        "modify_dashboard_item-by_name",
        dashboard_item_modify.modify_dashboard_item,
        dashboard_item_modify.ModifyDashboardItemInput,
        {"dashboard_name": "Dash", "item_name": "Sheet 1", "h": 60000},
        xpath=(
            f"{_DASH}//zone[@param='vert'][not(@layout-strategy-id)]"
            "/zone[@name='Sheet 1'][@is-fixed='true'][@fixed-size='540'][@h='60000']"
        ),
    ),
    Case(
        "modify_dashboard-fixed_size",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "width": 1000, "height": 700},
        xpath=f"{_DASH}/size[@sizing-mode='fixed'][@maxwidth='1000'][@minheight='700']",
    ),
    Case(
        "modify_dashboard-automatic_size",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {"dashboard_name": "Dash", "size_type": "automatic"},
        xpath=f"{_DASH}/size[@sizing-mode='automatic'][not(@maxwidth)]",
    ),
    Case(
        "modify_dashboard-range_size",
        dashboards.modify_dashboard,
        dashboards.ModifyDashboardInput,
        {
            "dashboard_name": "Dash",
            "size_type": "range",
            "min_width": 800,
            "min_height": 600,
            "max_width": 1600,
            "max_height": 1200,
        },
        xpath=(
            f"{_DASH}/size[@sizing-mode='range'][@minwidth='800'][@minheight='600']"
            "[@maxwidth='1600'][@maxheight='1200']"
        ),
    ),
    Case(
        "modify_dashboard_layout-all_node_types",
        dashboard_layout.modify_dashboard_layout,
        dashboard_layout.ModifyDashboardLayoutInput,
        {
            "dashboard_name": "Dash",
            "layout": {
                "type": "vertical_container",
                "children": [
                    {"type": "title"},
                    {"type": "text", "text": "Header"},
                    {
                        "type": "horizontal_container",
                        "children": [
                            {"type": "worksheet", "worksheet_name": "Sheet 1"},
                            {"type": "worksheet", "worksheet_name": "Sheet 2"},
                        ],
                    },
                    {
                        "type": "filter",
                        "worksheet_name": "Sheet 1",
                        "field_name": "Region",
                    },
                    {"type": "blank"},
                ],
            },
        },
        xpath=(
            f"/workbook[windows/window[@name='Dash']/viewpoints"
            f"/viewpoint[@name='Sheet 2']]{_DASH}/zones/zone[@param='vert']"
            "[zone[@type-v2='title']][zone[@type-v2='filter']][zone[@type-v2='empty']]"
            "/zone[@param='horz']/zone[@name='Sheet 2']"
        ),
        setup=(_REGION_FILTER,),
    ),
    Case(
        "modify_dashboard_layout-parameter",
        dashboard_layout.modify_dashboard_layout,
        dashboard_layout.ModifyDashboardLayoutInput,
        {
            "dashboard_name": "Dash",
            "layout": {
                "type": "vertical_container",
                "children": [
                    {"type": "parameter", "parameter_name": "Threshold"},
                    {"type": "worksheet", "worksheet_name": "Sheet 1"},
                ],
            },
        },
        xpath=(
            f"{_DASH}/zones/zone[@param='vert']/zone[1][@type-v2='paramctrl']"
            "[@param='[Parameters].[Parameter 1]'][not(@name)][not(zone)]"
        ),
    ),
]

_ACTION_CASES = [
    Case(
        "add_action-filter_all_fields",
        *_FILTER_ACTION,
        xpath=(
            "//actions/action[@caption='A'][source[@worksheet='Sheet 1']]"
            "/command[@command='tsc:tsl-filter']/param[@name='special-fields']"
        ),
        setup=(_SHEET_2_ON_DASH,),
    ),
    Case(
        "add_action-filter_mapped_fields",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "A",
            "action_type": "filter",
            "source_worksheets": ["Sheet 1"],
            "target_worksheets": ["Sheet 2"],
            "field_mappings": {"Region": "Region"},
        },
        xpath=(
            "//actions/action[@caption='A'][link[starts-with(@expression, 'tsl:')]]"
            "/command/param[@name='field-captions'][@value='Region']"
        ),
        setup=(_SHEET_2_ON_DASH,),
    ),
    Case(
        "add_action-highlight_on_hover",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "H",
            "action_type": "highlight",
            "source_worksheets": ["Sheet 1", "Sheet 2"],
            "target_worksheets": ["Sheet 1", "Sheet 2"],
            "activation": "hover",
        },
        xpath="//actions/action[@caption='H']/command[@command='tsc:brush']",
        setup=(_SHEET_2_ON_DASH,),
    ),
    Case(
        "add_action-highlight_fields",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "H",
            "action_type": "highlight",
            "source_worksheets": ["Sheet 1"],
            "target_worksheets": ["Sheet 2"],
            "highlight_fields": ["Region", "mn:Order Date:ok"],
        },
        xpath=(
            "//actions/action[@caption='H']/command[@command='tsc:brush']"
            "[not(param[@name='special-fields'])]"
            "/param[@name='field-captions'][@value='Region,MONTH(Order Date)']"
        ),
        setup=(_SHEET_2_ON_DASH,),
    ),
    Case(
        "add_action-url_on_menu",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "U",
            "action_type": "url",
            "source_worksheets": ["Sheet 1"],
            "url": "https://example.com/<Region>",
            "activation": "menu",
        },
        xpath=(
            "//actions/action[@caption='U'][not(command)]"
            "/link[@expression='https://example.com/<Region>']"
        ),
    ),
    Case(
        "add_action-go_to_sheet",
        actions.add_action,
        actions.AddActionInput,
        {
            "dashboard_name": "Dash",
            "action_name": "Go",
            "action_type": "go-to-sheet",
            "source_worksheets": ["Sheet 1"],
            "target_sheet_name": "Sheet 2",
        },
        xpath=(
            "//actions/nav-action[@caption='Go'][activation[@type='on-select']]"
            "/params/param[@name='sheet'][@value='Sheet 2']"
        ),
    ),
    Case(
        "add_action-change_parameter",
        actions.add_action,
        actions.AddActionInput,
        _CHOOSE_REGION,
        xpath=(
            "//actions/edit-parameter-action[@caption='Choose']"
            "[agg-type[@type='attr']][clear-option[@value='s:LROOT:']]"
            "/params/param[@name='target-parameter']"
        ),
        setup=(_REGION_PARAMETER,),
    ),
    Case(
        "remove_action-filter",
        actions.remove_action,
        actions.RemoveActionInput,
        {"action_name": "A"},
        xpath="/workbook[not(.//action[@caption='A'])]",
        setup=(_SHEET_2_ON_DASH, _FILTER_ACTION),
    ),
]

CASES = [*_DASHBOARD_CASES, *_OBJECT_CASES, *_ACTION_CASES]
