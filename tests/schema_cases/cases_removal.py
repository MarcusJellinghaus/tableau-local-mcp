"""Schema cases of removing a field together with the entries that describe it."""

from removal_samples import (
    MANUAL_SET,
    REGION_SET_INSTANCE,
    SPARE,
    SPARE_FOLDER,
    edits,
    in_sales,
    in_sheet_1_deps,
    number_format,
)
from schema_cases.schema_case import Case, parameter_copies

from tableau_local_mcp.tools import calc_fields, parameters, sets

_SALES = "//datasources/datasource[@name='federated.sales']"

# The unused manual set Region Set, with its InOut instance in the dependencies of Sheet 1
_REGION_SET_ON_SHEET_DEPS = edits(
    in_sales(MANUAL_SET), in_sheet_1_deps(REGION_SET_INSTANCE)
)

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
    Case(
        "remove_parameter-with_copies",
        parameters.tableau_remove_parameter,
        parameters.RemoveParameterInput,
        {"param_name": "Threshold"},
        xpath=(
            "/workbook[//datasource[@name='Parameters'][not(column)]]"
            "[not(//datasource-dependencies[@datasource='Parameters']/*)]"
        ),
        prepare=parameter_copies,
    ),
    Case(
        "remove_set-with_instance",
        sets.tableau_remove_set,
        sets.RemoveSetInput,
        {"set_name": "Region Set"},
        xpath=(
            f"/workbook[{_SALES}[not(group)]]"
            "[not(//column-instance[@column='[Region Set]'])]"
        ),
        prepare=_REGION_SET_ON_SHEET_DEPS,
    ),
]
