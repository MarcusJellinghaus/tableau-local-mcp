"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import formatting, groups_bins, parameters, sets, workbook

_PARAMETER_1 = "//datasource[@name='Parameters']/column[@caption='Threshold']"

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
