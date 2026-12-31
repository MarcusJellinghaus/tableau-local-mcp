"""Every schema case, in one list: the schema test and the reply snapshot both run it."""

from schema_cases import (
    cases_annotations,
    cases_dashboards,
    cases_datasource,
    cases_field_properties,
    cases_filters,
    cases_item_content,
    cases_look,
    cases_marks,
    cases_removal,
    cases_worksheets,
)

CASES = [
    *cases_worksheets.CASES,
    *cases_look.CASES,
    *cases_marks.CASES,
    *cases_annotations.CASES,
    *cases_datasource.CASES,
    *cases_field_properties.CASES,
    *cases_filters.CASES,
    *cases_dashboards.CASES,
    *cases_item_content.CASES,
    *cases_removal.CASES,
]
