"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case, parameter_copies

from tableau_local_mcp.tools import (
    calc_fields,
    field_organization,
    field_properties,
    filters_data_source,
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
    parameters.add_parameter,
    parameters.AddParameterInput,
    {
        "parameter_name": "Pick",
        "data_type": "integer",
        "current_value": "1",
        "allowable_values": "list",
        "values": ["1", "2"],
    },
)

_PARAMETER_CASES = [
    Case(
        "add_parameter-domain_all",
        parameters.add_parameter,
        parameters.AddParameterInput,
        {
            "parameter_name": "Free",
            "data_type": "string",
            "current_value": "x",
            "allowable_values": "all",
        },
        xpath="//column[@caption='Free'][@param-domain-type='any'][@value='\"x\"']",
    ),
    Case(
        "add_parameter-before_folders",
        parameters.add_parameter,
        parameters.AddParameterInput,
        {
            "parameter_name": "Limit",
            "data_type": "integer",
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
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "Threshold", "values": ["10", "20"]},
        xpath=f"{_PARAMETER_1}[@param-domain-type='list']/members/member[@value='20']",
    ),
    Case(
        "modify_parameter-list_to_range",
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "Pick", "min_value": "0", "max_value": "10"},
        xpath=(
            "//column[@caption='Pick'][@param-domain-type='range']"
            "/range[@min='0'][@max='10']"
        ),
        setup=(_LIST_PARAMETER,),
    ),
    Case(
        "modify_parameter-value",
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "Threshold", "current_value": "42"},
        xpath=f"{_PARAMETER_1}[@value='42'][calculation[@formula='42']]",
    ),
    Case(
        "modify_parameter-copies_value",
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "Threshold", "current_value": "42"},
        xpath=(
            f"/workbook[count({_COPIES})=4][not({_COPIES}[@value and @value!='42'])]"
            f"[not({_COPIES}/calculation[@formula!='42'])]"
        ),
        prepare=parameter_copies,
    ),
    Case(
        "modify_parameter-copies_range_to_list",
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "Threshold", "values": ["10", "20"]},
        xpath=(
            f"/workbook[count({_COPIES})=4][not({_COPIES}/range)]"
            f"[count({_COPIES}[@param-domain-type='list']/members[member[@value='20']])=4]"
        ),
        prepare=parameter_copies,
    ),
    Case(
        "remove_parameter-only_one",
        parameters.remove_parameter,
        parameters.RemoveParameterInput,
        {"parameter_name": "Threshold"},
        xpath="//datasource[@name='Parameters'][not(column)]",
    ),
]

_REGION_ALIAS = (
    field_organization.add_alias,
    field_organization.AddAliasInput,
    {"field_name": "Region", "aliases": {"East": "E"}},
)

_CALCULATION_CASES = [
    Case(
        "add_calculated_field-real",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Double", "formula": "[Amount] * 2"},
        xpath=(
            f"{_SALES}/column[@caption='Double'][@role='measure']"
            "/calculation[@formula='[Amount] * 2']"
        ),
    ),
    Case(
        "add_calculated_field-string",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Label", "formula": "[Region] + '!'", "data_type": "string"},
        xpath=f"{_SALES}/column[@caption='Label'][@role='dimension'][@type='nominal']",
    ),
    Case(
        "remove_calculated_field-profit_ratio",
        calc_fields.remove_calculated_field,
        calc_fields.RemoveCalculatedFieldInput,
        {"field_name": "Profit Ratio"},
        xpath=f"{_SALES}[not(column[@caption='Profit Ratio'])]",
    ),
    Case(
        "modify_calculated_field-profit_ratio",
        calc_fields.modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {"field_name": "Profit Ratio", "formula": "[Amount] * 2"},
        xpath=(
            f"{_SALES}/column[@caption='Profit Ratio']"
            "/calculation[@formula='[Amount] * 2']"
        ),
    ),
    Case(
        "add_calculated_field-table_calculation",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Running", "formula": "RUNNING_SUM(SUM([Amount]))"},
        xpath=(
            f"{_SALES}/column[@caption='Running']"
            "/calculation[@formula='RUNNING_SUM(SUM([Amount]))'][not(table-calc)]"
        ),
    ),
    Case(
        "add_calculated_field-compute_using_one_field",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {
            "field_name": "Running",
            "formula": "RUNNING_SUM(SUM([Amount]))",
            "compute_using": ["Region"],
        },
        xpath=(
            f"{_SALES}/column[@caption='Running']/calculation/table-calc"
            "[@ordering-field='[federated.sales].[Region]']"
        ),
    ),
    Case(
        "add_calculated_field-compute_using_two_fields",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {
            "field_name": "Running",
            "formula": "RUNNING_SUM(SUM([Amount]))",
            "compute_using": ["Region", "Order Date"],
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
        field_organization.add_alias,
        field_organization.AddAliasInput,
        {"field_name": "Profit Ratio", "aliases": {"1": "One"}},
        xpath=f"{_SALES}/column[@name='[Calculation_1]'][calculation]/aliases/alias",
    ),
    Case(
        "modify_folder-new",
        field_organization.modify_folder,
        field_organization.ModifyFolderInput,
        {"folder_name": "Main", "field_names": ["Region", "Amount"]},
        xpath=(
            f"{_SALES}/folders-common/folder[@name='Main']"
            "/folder-item[@name='[Amount]'][@type='field']"
        ),
    ),
    Case(
        "modify_folder-update",
        field_organization.modify_folder,
        field_organization.ModifyFolderInput,
        {"folder_name": "Main", "field_names": ["Order Date"]},
        xpath=(
            f"{_SALES}/folders-common/folder[@name='Main']"
            "[not(folder-item[@name='[Region]'])]/folder-item[@name='[Order Date]']"
        ),
        setup=(
            (
                field_organization.modify_folder,
                field_organization.ModifyFolderInput,
                {"folder_name": "Main", "field_names": ["Region"]},
            ),
        ),
    ),
    Case(
        "modify_hierarchy-new",
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {"hierarchy_name": "Geo", "field_names": ["Region", "Order Date"]},
        xpath=f"{_SALES}/drill-paths/drill-path[@name='Geo']/field[2][.='[Order Date]']",
    ),
    Case(
        "modify_hierarchy-move",
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {"hierarchy_name": "Geo", "field_names": ["Region"]},
        xpath=(
            f"{_SALES}/drill-paths"
            "[drill-path[@name='Items'][not(field[.='[Region]'])]]"
            "/drill-path[@name='Geo']/field[.='[Region]']"
        ),
        setup=(
            (
                field_organization.modify_hierarchy,
                field_organization.ModifyHierarchyInput,
                {"hierarchy_name": "Items", "field_names": ["Region", "Order Date"]},
            ),
        ),
    ),
    Case(
        "modify_data_source-sales",
        workbook.modify_data_source,
        workbook.ModifyDataSourceInput,
        {"data_source_name": "Sales", "new_name": "Revenue"},
        xpath=(
            "/workbook/datasources/datasource[@name='federated.sales'][@caption='Revenue']"
            "[not(//datasources/datasource[@name='federated.sales'][not(@caption='Revenue')])]"
        ),
    ),
]

_REGION_FILTER = (
    filters_data_source.add_data_source_filter,
    filters_data_source.AddDataSourceFilterInput,
    {"field_name": "Region", "include_values": ["East"]},
)

_DATASOURCE_FILTER_CASES = [
    Case(
        "add_data_source_filter-include",
        *_REGION_FILTER,
        xpath=(
            f"{_SALES}/filter[@class='categorical'][@column='[Region]']"
            "/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@member='\"East\"']"
        ),
    ),
    Case(
        "add_data_source_filter-exclude",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        {"field_name": "Region", "exclude_values": ["East", "West"]},
        xpath=f"{_SALES}/filter[@column='[Region]']/groupfilter/groupfilter[2]",
    ),
    Case(
        "add_data_source_filter-range",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        {"field_name": "Amount", "min_value": "0", "max_value": "100"},
        xpath=(
            f"{_SALES}/filter[@class='quantitative'][@column='[Amount]']"
            "[min='0'][max='100']"
        ),
    ),
    Case(
        "add_data_source_filter-replace",
        filters_data_source.add_data_source_filter,
        filters_data_source.AddDataSourceFilterInput,
        {"field_name": "Region", "include_values": ["West"]},
        xpath=f"{_SALES}[count(filter)=1]/filter//groupfilter[@member='\"West\"']",
        setup=(_REGION_FILTER,),
    ),
    Case(
        "remove_data_source_filter-one_field",
        filters_data_source.remove_data_source_filter,
        filters_data_source.RemoveDataSourceFilterInput,
        {"field_name": "Region"},
        xpath=f"{_SALES}[not(filter[@column='[Region]'])][filter[@column='[Amount]']]",
        setup=(
            _REGION_FILTER,
            (
                filters_data_source.add_data_source_filter,
                filters_data_source.AddDataSourceFilterInput,
                {"field_name": "Amount", "min_value": "0"},
            ),
        ),
    ),
    Case(
        "remove_data_source_filter-all",
        filters_data_source.remove_data_source_filter,
        filters_data_source.RemoveDataSourceFilterInput,
        {"remove_all": True},
        xpath=f"{_SALES}[not(filter)]",
        setup=(_REGION_FILTER,),
    ),
]

CASES = [
    Case(
        "add_group-lower_case_field",
        groups_bins.add_group,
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
        "modify_group-rename_and_remove",
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        {
            "field_name": "G",
            "rename_groups": {"North": "Up"},
            "remove_groups": ["South"],
        },
        xpath=(
            "//column[@caption='G']/calculation[count(bin)=1]"
            "/bin[@value='\"Up\"'][@default-name='false']"
        ),
        setup=(
            (
                groups_bins.add_group,
                groups_bins.AddGroupInput,
                {
                    "group_name": "G",
                    "field_name": "Region",
                    "groups": {"North": ["East"], "South": ["West"]},
                },
            ),
        ),
    ),
    Case(
        "modify_group-move_and_remove",
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        {
            "field_name": "G",
            "move_members": {"Up": ["East"]},
            "remove_members": ["South"],
        },
        xpath=(
            "//column[@caption='G']/calculation[count(bin/value)=2]"
            "/bin[@value='\"Up\"'][@default-name='false']"
            "/value[.='\"East\"']"
        ),
        setup=(
            (
                groups_bins.add_group,
                groups_bins.AddGroupInput,
                {
                    "group_name": "G",
                    "field_name": "Region",
                    "groups": {"North": ["East", "South", "West"]},
                },
            ),
        ),
    ),
    Case(
        "add_bin-amount",
        groups_bins.add_bin,
        groups_bins.AddBinInput,
        {"field_name": "Amount", "bin_size": 100},
        xpath="//column[@caption='Amount (bin)']/calculation[@formula='[Amount]']",
    ),
    Case(
        "modify_field-bin_size",
        field_properties.modify_field,
        field_properties.ModifyFieldInput,
        {"field_name": "Amount (bin)", "bin_size": 250},
        xpath="//column[@caption='Amount (bin)']/calculation[@size='250']",
        setup=(
            (
                groups_bins.add_bin,
                groups_bins.AddBinInput,
                {"field_name": "Amount", "bin_size": 500},
            ),
        ),
    ),
    Case(
        "modify_field_format-number",
        formatting.modify_field_format,
        formatting.ModifyFieldFormatInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        xpath="//column[@name='[Amount]'][@default-format='*$#,##0']",
    ),
    Case(
        "add_set-manual",
        sets.add_set,
        sets.AddSetInput,
        {"set_name": "S", "field_name": "region", "members": ["East", "West"]},
        xpath=(
            "//group[@caption='S']/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@level='[Region]'][@member='\"West\"']"
        ),
    ),
    Case(
        "add_set-top_5_by_amount",
        sets.add_set,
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
        sets.remove_set,
        sets.RemoveSetInput,
        {"set_name": "S"},
        xpath=f"{_SALES}[not(group)]",
        setup=(
            (
                sets.add_set,
                sets.AddSetInput,
                {"set_name": "S", "field_name": "Region", "members": ["East"]},
            ),
        ),
    ),
    Case(
        "modify_set-add_member",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "S", "add_members": ["West"]},
        xpath=(
            "//group[@caption='S']/groupfilter[@function='union']"
            "/groupfilter[@function='member'][@member='\"West\"']"
        ),
        setup=(
            (
                sets.add_set,
                sets.AddSetInput,
                {"set_name": "S", "field_name": "Region", "members": ["East"]},
            ),
        ),
    ),
    Case(
        "modify_set-top_n",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "Top", "top_n": 10, "top_by_field": "Profit Ratio"},
        xpath=(
            "//group[@caption='Top']"
            "/groupfilter[@function='end'][@count='10'][@end='top']"
            "/groupfilter[@function='order'][@expression='[Calculation_1]']"
        ),
        setup=(
            (
                sets.add_set,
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
        sets.add_set,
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
        workbook.modify_connection,
        workbook.ModifyConnectionInput,
        {"data_source_name": "Sales", "file_name": "b.csv"},
        xpath=(
            "//datasource[@name='federated.sales']/connection[@class='federated']"
            "[not(@filename)]/named-connections/named-connection"
            "/connection[@filename='b.csv']"
        ),
        prepare=_federated_sales,
    ),
]
