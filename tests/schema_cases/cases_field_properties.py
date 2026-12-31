"""Schema cases of modify_field: each property, and a rename with an action."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import actions, field_organization, field_properties

_SALES = "//datasources/datasource[@name='federated.sales']"

_REGION_ALIAS = (
    field_organization.add_alias,
    field_organization.AddAliasInput,
    {"field_name": "Region", "aliases": {"East": "E"}},
)

_TOOL = (
    field_properties.modify_field,
    field_properties.SetFieldPropertiesInput,
)

_URL_ACTION = (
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
)

CASES = [
    Case(
        "modify_field-new_name",
        *_TOOL,
        {"field_name": "Region", "new_name": "Area"},
        xpath=(
            f"{_SALES}/column[@name='[Region]'][@caption='Area']"
            "/ancestor::workbook//worksheet[@name='Sheet 1']"
            "//datasource-dependencies/column[@name='[Region]'][@caption='Area']"
        ),
    ),
    Case(
        "modify_field-new_name_with_action",
        *_TOOL,
        {"field_name": "Region", "new_name": "Area"},
        xpath="//actions/action[@caption='U']/link[@expression='https://example.com/<Area>']",
        setup=(_URL_ACTION,),
    ),
    Case(
        "modify_field-description",
        *_TOOL,
        {"field_name": "Region", "description": "Sales region"},
        xpath=(
            f"{_SALES}/column[@name='[Region]']/desc/formatted-text"
            "/run[text()='Sales region']"
        ),
    ),
    Case(
        "modify_field-description_calculated_field",
        *_TOOL,
        {"field_name": "Profit Ratio", "description": "Share"},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][calculation]/desc",
    ),
    Case(
        "modify_field-description_aliased_field",
        *_TOOL,
        {"field_name": "Region", "description": "Sales region"},
        xpath=f"{_SALES}/column[@name='[Region]'][aliases]/desc",
        setup=(_REGION_ALIAS,),
    ),
    Case(
        "modify_field-hidden",
        *_TOOL,
        {"field_name": "Profit Ratio", "hidden": True},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][@hidden='true']",
    ),
    Case(
        "modify_field-unhide",
        *_TOOL,
        {"field_name": "Profit Ratio", "hidden": False},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][not(@hidden)]",
        setup=((*_TOOL, {"field_name": "Profit Ratio", "hidden": True}),),
    ),
    Case(
        "modify_field-aggregation",
        *_TOOL,
        {"field_name": "Amount", "aggregation": "avg"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@aggregation='Avg']",
    ),
    Case(
        "modify_field-role",
        *_TOOL,
        {"field_name": "Amount", "role": "dimension"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@role='dimension'][@type='ordinal']",
    ),
    Case(
        "modify_field-role_date_to_dimension",
        *_TOOL,
        {"field_name": "Order Date", "role": "dimension"},
        xpath=(
            f"{_SALES}/column[@name='[Order Date]'][@role='dimension'][@type='ordinal']"
        ),
        # Order Date is a dimension in BASE_TWB; as a measure first, the call changes it
        setup=((*_TOOL, {"field_name": "Order Date", "role": "measure"}),),
    ),
    Case(
        "modify_field-role_to_measure",
        *_TOOL,
        {"field_name": "Region", "role": "measure"},
        xpath=f"{_SALES}/column[@name='[Region]'][@role='measure']",
    ),
    Case(
        "modify_field-geographic_role",
        *_TOOL,
        {"field_name": "Region", "geographic_role": "state"},
        xpath=f"{_SALES}/column[@name='[Region]'][@semantic-role='[State].[Name]']",
    ),
    Case(
        "modify_field-geographic_role_none",
        *_TOOL,
        {"field_name": "Region", "geographic_role": "none"},
        xpath=f"{_SALES}/column[@name='[Region]'][not(@semantic-role)]",
        setup=((*_TOOL, {"field_name": "Region", "geographic_role": "state"}),),
    ),
]
