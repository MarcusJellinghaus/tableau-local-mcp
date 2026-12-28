"""Schema cases of tableau_set_field_properties: each property, and a rename with an action."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import actions, field_organization, field_properties

_SALES = "//datasources/datasource[@name='federated.sales']"

_REGION_ALIAS = (
    field_organization.tableau_add_alias,
    field_organization.AddAliasInput,
    {"field_name": "Region", "aliases": {"East": "E"}},
)

_TOOL = (
    field_properties.tableau_set_field_properties,
    field_properties.SetFieldPropertiesInput,
)

_URL_ACTION = (
    actions.tableau_add_action,
    actions.AddActionInput,
    {
        "dashboard_name": "Dash",
        "action_name": "U",
        "action_type": "url",
        "source_worksheets": ["Sheet 1"],
        "url": "https://example.com/<Region>",
        "activation": "on-menu",
    },
)

CASES = [
    Case(
        "set_field_properties-new_name",
        *_TOOL,
        {"field_name": "Region", "new_name": "Area"},
        xpath=(
            f"{_SALES}/column[@name='[Region]'][@caption='Area']"
            "/ancestor::workbook//worksheet[@name='Sheet 1']"
            "//datasource-dependencies/column[@name='[Region]'][@caption='Area']"
        ),
    ),
    Case(
        "set_field_properties-new_name_with_action",
        *_TOOL,
        {"field_name": "Region", "new_name": "Area"},
        xpath="//actions/action[@caption='U']/link[@expression='https://example.com/<Area>']",
        setup=(_URL_ACTION,),
    ),
    Case(
        "set_field_properties-description",
        *_TOOL,
        {"field_name": "Region", "description": "Sales region"},
        xpath=(
            f"{_SALES}/column[@name='[Region]']/desc/formatted-text"
            "/run[text()='Sales region']"
        ),
    ),
    Case(
        "set_field_properties-description_calculated_field",
        *_TOOL,
        {"field_name": "Profit Ratio", "description": "Share"},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][calculation]/desc",
    ),
    Case(
        "set_field_properties-description_aliased_field",
        *_TOOL,
        {"field_name": "Region", "description": "Sales region"},
        xpath=f"{_SALES}/column[@name='[Region]'][aliases]/desc",
        setup=(_REGION_ALIAS,),
    ),
    Case(
        "set_field_properties-hidden",
        *_TOOL,
        {"field_name": "Profit Ratio", "hidden": True},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][@hidden='true']",
    ),
    Case(
        "set_field_properties-unhide",
        *_TOOL,
        {"field_name": "Profit Ratio", "hidden": False},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][not(@hidden)]",
        setup=((*_TOOL, {"field_name": "Profit Ratio", "hidden": True}),),
    ),
    Case(
        "set_field_properties-aggregation",
        *_TOOL,
        {"field_name": "Amount", "aggregation": "avg"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@aggregation='Avg']",
    ),
    Case(
        "set_field_properties-role",
        *_TOOL,
        {"field_name": "Amount", "role": "dimension"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@role='dimension'][@type='ordinal']",
    ),
    Case(
        "set_field_properties-role_date_to_dimension",
        *_TOOL,
        {"field_name": "Order Date", "role": "dimension"},
        xpath=(
            f"{_SALES}/column[@name='[Order Date]'][@role='dimension'][@type='ordinal']"
        ),
        # Order Date is a dimension in BASE_TWB; as a measure first, the call changes it
        setup=((*_TOOL, {"field_name": "Order Date", "role": "measure"}),),
    ),
    Case(
        "set_field_properties-role_to_measure",
        *_TOOL,
        {"field_name": "Region", "role": "measure"},
        xpath=f"{_SALES}/column[@name='[Region]'][@role='measure']",
    ),
    Case(
        "set_field_properties-geo_role",
        *_TOOL,
        {"field_name": "Region", "geo_role": "state"},
        xpath=f"{_SALES}/column[@name='[Region]'][@semantic-role='[State].[Name]']",
    ),
    Case(
        "set_field_properties-geo_role_none",
        *_TOOL,
        {"field_name": "Region", "geo_role": "none"},
        xpath=f"{_SALES}/column[@name='[Region]'][not(@semantic-role)]",
        setup=((*_TOOL, {"field_name": "Region", "geo_role": "state"}),),
    ),
]
