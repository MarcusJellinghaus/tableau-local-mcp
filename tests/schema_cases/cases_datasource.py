"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import formatting, groups_bins, sets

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
]
