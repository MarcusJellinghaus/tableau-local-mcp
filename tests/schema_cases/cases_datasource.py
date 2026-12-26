"""Schema cases of the tools that change a datasource's fields."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import formatting

CASES = [
    Case(
        "format_field-number",
        formatting.tableau_format_field,
        formatting.FormatFieldInput,
        {"field_name": "Amount", "format_string": "$#,##0"},
        xpath="//column[@name='[Amount]'][@default-format='*$#,##0']",
    ),
]
