"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import formatting, groups_bins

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
]
