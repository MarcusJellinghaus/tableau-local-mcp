"""Schema cases of removing a field together with the entries that describe it."""

from removal_samples import SPARE, SPARE_FOLDER, edits, in_sales, number_format
from schema_cases.schema_case import Case

from tableau_local_mcp.tools import calc_fields

_SALES = "//datasources/datasource[@name='federated.sales']"

# The unused field Spare in a folder, with a default sort and a number format
_SPARE_DESCRIBED = edits(
    in_sales(SPARE),
    in_sales(SPARE_FOLDER),
    in_sales(
        f"<style><style-rule element='cell'>{number_format('[Spare]')}"
        "</style-rule></style>"
    ),
    in_sales(
        "<default-sorts><computed-sort column='[Spare]' direction='DESC' "
        "using='[Amount]' /></default-sorts>"
    ),
)

CASES = [
    Case(
        "remove_calculated_field-with_entries",
        calc_fields.tableau_remove_calculated_field,
        calc_fields.RemoveCalculatedFieldInput,
        {"field_name": "Spare"},
        xpath=(
            f"{_SALES}[not(column[@caption='Spare'])][not(default-sorts)]"
            "[not(.//folder-item)][not(.//format[@field='[Spare]'])]"
        ),
        prepare=_SPARE_DESCRIBED,
    ),
]
