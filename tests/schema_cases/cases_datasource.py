"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case, parameter_copies

from tableau_local_mcp.tools import (
    calc_fields,
    field_organization,
    field_properties,
    filters_datasource,
    formatting,
    groups_bins,
    parameters,
    sets,
    workbook,
)

_PARAMETER_1 = "//datasource[@name='Parameters']/column[@caption='Threshold']"

# The copies of Threshold that parameter_copies adds
_COPIES = (
    "//datasource-dependencies[@datasource='Parameters']/column[@name='[Parameter 1]']"
)

_SALES = "//datasources/datasource[@name='federated.sales']"

_SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
)


def _federated_sales(twb: str) -> str:
    """Return the base workbook whose Sales datasource has one named textscan connection."""
    assert _SALES_OPEN in twb
    return twb.replace(
        _SALES_OPEN,
        _SALES_OPEN + "<connection class='federated'><named-connections>"
        "<named-connection caption='a' name='textscan.a'>"
        "<connection class='textscan' directory='.' filename='a.csv' />"
        "</named-connection></named-connections></connection>",
    )


def _folders_in_parameters(twb: str) -> str:
    """Return the base workbook whose Parameters datasource ends in <folders-common>."""
    end = twb.index("</column>", twb.index("<datasource hasconnection='false'"))
    at = end + len("</column>")
    return (
        twb[:at] + "<folders-common><folder name='Inputs'>"
        "<folder-item name='[Parameter 1]' type='field' /></folder></folders-common>"
        + twb[at:]
    )


_LIST_PARAMETER = (
    parameters.tableau_add_parameter,
    parameters.AddParameterInput,
    {
        "param_name": "Pick",
        "datatype": "integer",
        "current_value": "1",
        "domain_type": "list",
        "allowed_values": ["1", "2"],
    },
)

_PARAMETER_CASES = [
    Case(
        "add_parameter-domain_all",
        parameters.tableau_add_parameter,
        parameters.AddParameterInput,
        {
            "param_name": "Free",
            "datatype": "string",
            "current_value": "x",
            "domain_type": "all",
        },
        xpath="//column[@caption='Free'][@param-domain-type='any'][@value='\"x\"']",
    ),
    Case(
        "add_parameter-before_folders",
        parameters.tableau_add_parameter,
        parameters.AddParameterInput,
        {
            "param_name": "Limit",
            "datatype": "integer",
            "current_value": "5",
            "min_value": "0",
            "max_value": "10",
        },
        xpath=(
            "//datasource[@name='Parameters']/column[@caption='Limit']"
            "[range[@min='0'][@max='10']][following-sibling::folders-common]"
        ),
        prepare=_folders_in_parameters,
    ),
    Case(
        "modify_parameter-range_to_list",
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        {"param_name": "Threshold", "new_allowed_values": ["10", "20"]},
        xpath=f"{_PARAMETER_1}[@param-domain-type='list']/members/member[@value='20']",
    ),
    Case(
        "modify_parameter-list_to_range",
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        {"param_name": "Pick", "new_min": "0", "new_max": "10"},
        xpath=(
            "//column[@caption='Pick'][@param-domain-type='range']"
            "/range[@min='0'][@max='10']"
        ),
        setup=(_LIST_PARAMETER,),
    ),
    Case(
        "modify_parameter-value",
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        {"param_name": "Threshold", "new_value": "42"},
        xpath=f"{_PARAMETER_1}[@value='42'][calculation[@formula='42']]",
    ),
    Case(
        "modify_parameter-copies_value",
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        {"param_name": "Threshold", "new_value": "42"},
        xpath=(
            f"/workbook[count({_COPIES})=4][not({_COPIES}[@value and @value!='42'])]"
            f"[not({_COPIES}/calculation[@formula!='42'])]"
        ),
        prepare=parameter_copies,
    ),
    Case(
        "modify_parameter-copies_range_to_list",
        parameters.tableau_modify_parameter,
        parameters.ModifyParameterInput,
        {"param_name": "Threshold", "new_allowed_values": ["10", "20"]},
        xpath=(
            f"/workbook[count({_COPIES})=4][not({_COPIES}/range)]"
            f"[count({_COPIES}[@param-domain-type='list']/members[member[@value='20']])=4]"
        ),
        prepare=parameter_copies,
    ),
    Case(
        "remove_parameter-only_one",
        parameters.tableau_remove_parameter,
        parameters.RemoveParameterInput,
        {"param_name": "Threshold"},
        xpath="//datasource[@name='Parameters'][not(column)]",
    ),
]

_REGION_ALIAS = (
    field_organization.tableau_add_alias,
    field_organization.AddAliasInput,
    {"field_name": "Region", "aliases": {"East": "E"}},
)

_CALCULATION_CASES = [
    Case(
        "add_calculated_field-real",
        calc_fields.tableau_add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Double", "formula": "[Amount] * 2"},
        xpath=(
            f"{_SALES}/column[@caption='Double'][@role='measure']"
            "/calculation[@formula='[Amount] * 2']"
        ),
    ),
    Case(
        "add_calculated_field-string",
        calc_fields.tableau_add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Label", "formula": "[Region] + '!'", "datatype": "string"},
        xpath=f"{_SALES}/column[@caption='Label'][@role='dimension'][@type='nominal']",
    ),
    Case(
        "remove_calculated_field-profit_ratio",
        calc_fields.tableau_remove_calculated_field,
        calc_fields.RemoveCalculatedFieldInput,
        {"field_name": "Profit Ratio"},
        xpath=f"{_SALES}[not(column[@caption='Profit Ratio'])]",
    ),
    Case(
        "modify_calculated_field-profit_ratio",
        calc_fields.tableau_modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {"field_name": "Profit Ratio", "new_formula": "[Amount] * 2"},
        xpath=(
            f"{_SALES}/column[@caption='Profit Ratio']"
            "/calculation[@formula='[Amount] * 2']"
        ),
    ),
    Case(
        "add_table_calculation-no_addressing",
        field_organization.tableau_add_table_calculation,
        field_organization.AddTableCalculationInput,
        {"field_name": "Running", "formula": "RUNNING_SUM(SUM([Amount]))"},
        xpath=(
            f"{_SALES}/column[@caption='Running']"
            "/calculation[@formula='RUNNING_SUM(SUM([Amount]))'][not(table-calc)]"
        ),
    ),
    Case(
        "add_table_calculation-one_field",
        field_organization.tableau_add_table_calculation,
        field_organization.AddTableCalculationInput,
        {
            "field_name": "Running",
            "formula": "RUNNING_SUM(SUM([Amount]))",
            "addressing": "Region",
        },
        xpath=(
            f"{_SALES}/column[@caption='Running']/calculation/table-calc"
            "[@ordering-field='[federated.sales].[Region]']"
        ),
    ),
    Case(
        "add_table_calculation-two_fields",
        field_organization.tableau_add_table_calculation,
        field_organization.AddTableCalculationInput,
        {
            "field_name": "Running",
            "formula": "RUNNING_SUM(SUM([Amount]))",
            "addressing": "Region, Order Date",
        },
        xpath=(
            f"{_SALES}/column[@caption='Running']/calculation/table-calc"
            "/order[@field='[federated.sales].[Order Date]']"
        ),
    ),
]

_FIELD_CASES = [
    Case(
        "add_alias-dimension",
        *_REGION_ALIAS,
        xpath=f"{_SALES}/column[@name='[Region]']/aliases/alias[@key='\"East\"'][@value='E']",
    ),
    Case(
        "add_alias-calculated_field",
        field_organization.tableau_add_alias,
        field_organization.AddAliasInput,
        {"field_name": "Profit Ratio", "aliases": {"1": "One"}},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][calculation]/aliases/alias",
    ),
    Case(
        "organize_folders-new",
        field_organization.tableau_organize_folders,
        field_organization.OrganizeFoldersInput,
        {"folder_name": "Main", "field_names": ["Region", "Amount"]},
        xpath=(
            f"{_SALES}/folders-common/folder[@name='Main']"
            "/folder-item[@name='[Amount]'][@type='field']"
        ),
    ),
    Case(
        "organize_folders-update",
        field_organization.tableau_organize_folders,
        field_organization.OrganizeFoldersInput,
        {"folder_name": "Main", "field_names": ["Order Date"]},
        xpath=(
            f"{_SALES}/folders-common/folder[@name='Main']"
            "[not(folder-item[@name='[Region]'])]/folder-item[@name='[Order Date]']"
        ),
        setup=(
            (
                field_organization.tableau_organize_folders,
                field_organization.OrganizeFoldersInput,
                {"folder_name": "Main", "field_names": ["Region"]},
            ),
        ),
    ),
    Case(
        "hide_field-hide",
        field_properties.tableau_hide_field,
        field_properties.HideFieldInput,
        {"field_name": "Profit Ratio"},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][@hidden='true']",
    ),
    Case(
        "hide_field-unhide",
        field_properties.tableau_hide_field,
        field_properties.HideFieldInput,
        {"field_name": "Profit Ratio", "hidden": False},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][not(@hidden)]",
        setup=(
            (
                field_properties.tableau_hide_field,
                field_properties.HideFieldInput,
                {"field_name": "Profit Ratio"},
            ),
        ),
    ),
    Case(
        "set_field_description-dimension",
        field_properties.tableau_set_field_description,
        field_properties.SetFieldDescriptionInput,
        {"field_name": "Region", "description": "Sales region"},
        xpath=(
            f"{_SALES}/column[@name='[Region]']/desc/formatted-text"
            "/run[text()='Sales region']"
        ),
    ),
    Case(
        "set_field_description-calculated_field",
        field_properties.tableau_set_field_description,
        field_properties.SetFieldDescriptionInput,
        {"field_name": "Profit Ratio", "description": "Share"},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][calculation]/desc",
    ),
    Case(
        "set_field_description-aliased_field",
        field_properties.tableau_set_field_description,
        field_properties.SetFieldDescriptionInput,
        {"field_name": "Region", "description": "Sales region"},
        xpath=f"{_SALES}/column[@name='[Region]'][aliases]/desc",
        setup=(_REGION_ALIAS,),
    ),
    Case(
        "set_default_aggregation-avg",
        field_properties.tableau_set_default_aggregation,
        field_properties.SetDefaultAggregationInput,
        {"field_name": "Amount", "aggregation": "avg"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@aggregation='Avg']",
    ),
    Case(
        "convert_field_role-to_dimension",
        field_properties.tableau_convert_field_role,
        field_properties.ConvertFieldRoleInput,
        {"field_name": "Amount", "new_role": "dimension"},
        xpath=f"{_SALES}/column[@name='[Amount]'][@role='dimension'][@type='ordinal']",
    ),
    Case(
        "convert_field_role-date-to_dimension",
        field_properties.tableau_convert_field_role,
        field_properties.ConvertFieldRoleInput,
        {"field_name": "Order Date", "new_role": "dimension"},
        xpath=(
            f"{_SALES}/column[@name='[Order Date]'][@role='dimension'][@type='ordinal']"
        ),
        # Order Date is a dimension in BASE_TWB; as a measure first, the call changes it
        setup=(
            (
                field_properties.tableau_convert_field_role,
                field_properties.ConvertFieldRoleInput,
                {"field_name": "Order Date", "new_role": "measure"},
            ),
        ),
    ),
    Case(
        "convert_field_role-to_measure",
        field_properties.tableau_convert_field_role,
        field_properties.ConvertFieldRoleInput,
        {"field_name": "Region", "new_role": "measure"},
        xpath=f"{_SALES}/column[@name='[Region]'][@role='measure']",
    ),
    Case(
        "set_geo_role-state",
        field_properties.tableau_set_geo_role,
        field_properties.SetGeoRoleInput,
        {"field_name": "Region", "geo_role": "State"},
        xpath=f"{_SALES}/column[@name='[Region]'][@semantic-role='[State].[Name]']",
    ),
    Case(
        "set_geo_role-none",
        field_properties.tableau_set_geo_role,
        field_properties.SetGeoRoleInput,
        {"field_name": "Region", "geo_role": "none"},
        xpath=f"{_SALES}/column[@name='[Region]'][not(@semantic-role)]",
        setup=(
            (
                field_properties.tableau_set_geo_role,
                field_properties.SetGeoRoleInput,
                {"field_name": "Region", "geo_role": "State"},
            ),
        ),
    ),
    Case(
        "set_datasource_caption-sales",
        workbook.tableau_set_datasource_caption,
        workbook.SetDatasourceCaptionInput,
        {"datasource_name": "Sales", "new_caption": "Revenue"},
        xpath=(
            "/workbook/datasources/datasource[@name='federated.sales'][@caption='Revenue']"
            "[not(//datasources/datasource[@name='federated.sales'][not(@caption='Revenue')])]"
        ),
    ),
]

_REGION_FILTER = (
    filters_datasource.tableau_add_datasource_filter,
    filters_datasource.AddDatasourceFilterInput,
    {"field_name": "Region", "include_values": ["East"]},
)

_DATASOURCE_FILTER_CASES = [
    Case(
        "add_datasource_filter-include",
        *_REGION_FILTER,
        xpath=(
            f"{_SALES}/filter[@class='categorical'][@column='[Region]']"
            "/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@member='\"East\"']"
        ),
    ),
    Case(
        "add_datasource_filter-exclude",
        filters_datasource.tableau_add_datasource_filter,
        filters_datasource.AddDatasourceFilterInput,
        {"field_name": "Region", "exclude_values": ["East", "West"]},
        xpath=f"{_SALES}/filter[@column='[Region]']/groupfilter/groupfilter[2]",
    ),
    Case(
        "add_datasource_filter-range",
        filters_datasource.tableau_add_datasource_filter,
        filters_datasource.AddDatasourceFilterInput,
        {"field_name": "Amount", "min_value": "0", "max_value": "100"},
        xpath=(
            f"{_SALES}/filter[@class='quantitative'][@column='[Amount]']"
            "[min='0'][max='100']"
        ),
    ),
    Case(
        "add_datasource_filter-replace",
        filters_datasource.tableau_add_datasource_filter,
        filters_datasource.AddDatasourceFilterInput,
        {"field_name": "Region", "include_values": ["West"]},
        xpath=f"{_SALES}[count(filter)=1]/filter//groupfilter[@member='\"West\"']",
        setup=(_REGION_FILTER,),
    ),
    Case(
        "remove_datasource_filter-one_field",
        filters_datasource.tableau_remove_datasource_filter,
        filters_datasource.RemoveDatasourceFilterInput,
        {"field_name": "Region"},
        xpath=f"{_SALES}[not(filter[@column='[Region]'])][filter[@column='[Amount]']]",
        setup=(
            _REGION_FILTER,
            (
                filters_datasource.tableau_add_datasource_filter,
                filters_datasource.AddDatasourceFilterInput,
                {"field_name": "Amount", "min_value": "0"},
            ),
        ),
    ),
    Case(
        "remove_datasource_filter-all",
        filters_datasource.tableau_remove_datasource_filter,
        filters_datasource.RemoveDatasourceFilterInput,
        {},
        xpath=f"{_SALES}[not(filter)]",
        setup=(_REGION_FILTER,),
    ),
]

CASES = [
    Case(
        "add_group-lower_case_field",
        groups_bins.tableau_add_group,
        groups_bins.AddGroupInput,
        {
            "group_name": "G",
            "field_name": "region",
            "groups": {"North": ["East", "West"]},
        },
        xpath=(
            "//column[@caption='G']/calculation[@column='[Region]']"
            "/bin[@value='\"North\"']/value"
        ),
    ),
    Case(
        "add_bin-amount",
        groups_bins.tableau_add_bin,
        groups_bins.AddBinInput,
        {"field_name": "Amount", "bin_size": 100},
        xpath="//column[@caption='Amount (bin)']/calculation[@formula='[Amount]']",
    ),
    Case(
        "format_field-number",
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        xpath="//column[@name='[Amount]'][@default-format='*$#,##0']",
    ),
    Case(
        "add_set-manual",
        sets.tableau_add_set,
        sets.AddSetInput,
        {"set_name": "S", "field_name": "region", "members": ["East", "West"]},
        xpath=(
            "//group[@caption='S']/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@level='[Region]'][@member='\"West\"']"
        ),
    ),
    Case(
        "add_set-top_5_by_amount",
        sets.tableau_add_set,
        sets.AddSetInput,
        {
            "set_name": "Top",
            "field_name": "Region",
            "top_n": 5,
            "top_by_field": "Amount",
        },
        xpath=(
            "//group[@caption='Top']"
            "/groupfilter[@function='end'][@count='5'][@end='top'][@units='records']"
            "/groupfilter[@function='order'][@expression='SUM([Amount])']"
            "/groupfilter[@function='level-members'][@level='[Region]']"
        ),
    ),
    Case(
        "remove_set-manual",
        sets.tableau_remove_set,
        sets.RemoveSetInput,
        {"set_name": "S"},
        xpath=f"{_SALES}[not(group)]",
        setup=(
            (
                sets.tableau_add_set,
                sets.AddSetInput,
                {"set_name": "S", "field_name": "Region", "members": ["East"]},
            ),
        ),
    ),
    Case(
        "modify_set-add_member",
        sets.tableau_modify_set,
        sets.ModifySetInput,
        {"set_name": "S", "add_members": ["West"]},
        xpath=(
            "//group[@caption='S']/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@member='\"West\"']"
        ),
        setup=(
            (
                sets.tableau_add_set,
                sets.AddSetInput,
                {"set_name": "S", "field_name": "Region", "members": ["East"]},
            ),
        ),
    ),
    Case(
        "modify_set-top_n",
        sets.tableau_modify_set,
        sets.ModifySetInput,
        {"set_name": "Top", "new_top_n": 10, "new_top_by_field": "Profit Ratio"},
        xpath=(
            "//group[@caption='Top']"
            "/groupfilter[@function='end'][@count='10'][@end='top']"
            "/groupfilter[@function='order'][@expression='[Calculation_1]']"
        ),
        setup=(
            (
                sets.tableau_add_set,
                sets.AddSetInput,
                {
                    "set_name": "Top",
                    "field_name": "Region",
                    "top_n": 5,
                    "top_by_field": "Amount",
                },
            ),
        ),
    ),
    Case(
        "add_set-bottom_3_by_calculation",
        sets.tableau_add_set,
        sets.AddSetInput,
        {
            "set_name": "Bottom",
            "field_name": "Region",
            "top_n": 3,
            "top_direction": "bottom",
            "top_by_field": "Profit Ratio",
        },
        xpath=(
            "//group[@caption='Bottom']/groupfilter[@end='bottom']"
            "/groupfilter[@expression='[Calculation_1]']"
        ),
    ),
    *_PARAMETER_CASES,
    *_CALCULATION_CASES,
    *_FIELD_CASES,
    *_DATASOURCE_FILTER_CASES,
    Case(
        "modify_connection-federated_filename",
        workbook.tableau_modify_connection,
        workbook.ModifyConnectionInput,
        {"datasource_name": "Sales", "filename": "b.csv"},
        xpath=(
            "//datasource[@name='federated.sales']/connection[@class='federated']"
            "[not(@filename)]/named-connections/named-connection"
            "/connection[@filename='b.csv']"
        ),
        prepare=_federated_sales,
    ),
]
