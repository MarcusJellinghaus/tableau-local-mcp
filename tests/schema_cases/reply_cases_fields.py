"""Reply cases of the field and datasource tools and of tableau_save_workbook."""

import re

from schema_cases.cases_datasource import _federated_sales
from schema_cases.cases_field_properties import _URL_ACTION
from schema_cases.schema_case import COPIES_TWB, Call, ReplyCase

from tableau_local_mcp.tools import (
    encodings,
    field_organization,
    field_properties,
    workbook,
)


def _folder(name: str, fields: list[str]) -> Call:
    """Return the setup call that sets a folder of Sales to the given fields."""
    return (
        field_organization.tableau_organize_folders,
        field_organization.OrganizeFoldersInput,
        {"folder_name": name, "field_names": fields},
    )


def _encode_internal_name(reply: str) -> Call:
    """Return a call that puts the field named in the reply by internal name on color."""
    match = re.search(r"\((\[[^\]]+\])\)", reply)
    assert match, reply
    return (
        encodings.tableau_add_encoding,
        encodings.AddEncodingInput,
        {"worksheet_name": "Sheet 1", "encoding_type": "color", "field_name": match[1]},
    )


REPLY_CASES_FIELDS = [
    ReplyCase(
        "set_field_properties-rename_reply",
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        {"field_name": "Region", "new_name": "Area", "geo_role": "State"},
        setup=(_URL_ACTION,),
        expect=(
            "Changed field 'Region': name 'Region' → 'Area',"
            " geographic role (not set) → state."
            " Also updated: 1 sheet copy, action 'U'.",
        ),
        absent=("saved", "example.com"),
    ),
    ReplyCase(
        "set_field_properties-role_reply",
        field_properties.tableau_set_field_properties,
        field_properties.SetFieldPropertiesInput,
        {"field_name": "Amount", "role": "dimension"},
        expect=("Changed field 'Amount': role measure → dimension.",),
        absent=("saved",),
    ),
    ReplyCase(
        "add_alias-no_alias_to_remove",
        field_organization.tableau_add_alias,
        field_organization.AddAliasInput,
        {"field_name": "Region", "aliases": {"East": "E", "North": "North"}},
        expect=("Updated aliases of 'Region'. No alias to remove: 'North'.",),
        absent=("'E'", "saved"),
    ),
    ReplyCase(
        "organize_folders-left_and_moved",
        field_organization.tableau_organize_folders,
        field_organization.OrganizeFoldersInput,
        {"folder_name": "Main", "field_names": ["Amount", "Order Date"]},
        setup=(_folder("Old", ["Amount"]), _folder("Main", ["Region"])),
        expect=(
            "Set folder 'Main'.",
            "No longer in this folder: Region.",
            "Moved from folder 'Old': Amount.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "add_table_calculation-internal_name",
        field_organization.tableau_add_table_calculation,
        field_organization.AddTableCalculationInput,
        {"field_name": "Running", "formula": "RUNNING_SUM(SUM([Amount]))"},
        expect=("Added table calculation 'Running' ([Calculation_Running]).",),
        absent=("RUNNING_SUM", "saved"),
        then=_encode_internal_name,
    ),
    ReplyCase(
        "set_datasource_caption-references",
        workbook.tableau_set_datasource_caption,
        workbook.SetDatasourceCaptionInput,
        {"datasource_name": "Sales", "new_caption": "Revenue"},
        expect=("Renamed datasource 'Sales' → 'Revenue', 2 references updated.",),
        absent=("saved",),
    ),
    ReplyCase(
        "set_datasource_caption-no_references",
        workbook.tableau_set_datasource_caption,
        workbook.SetDatasourceCaptionInput,
        {"datasource_name": "Targets", "new_caption": "Goals"},
        prepare=lambda _: COPIES_TWB,
        expect=("Renamed datasource 'Targets' → 'Goals', no references updated.",),
    ),
    ReplyCase(
        "modify_connection-username_hidden",
        workbook.tableau_modify_connection,
        workbook.ModifyConnectionInput,
        {"datasource_name": "Sales", "username": "alice", "server": "db1"},
        prepare=_federated_sales,
        expect=(
            "Modified connection of 'Sales': server (not set) → 'db1', "
            "username changed.",
        ),
        absent=("alice", "saved"),
    ),
    ReplyCase(
        "modify_connection-absolute_path",
        workbook.tableau_modify_connection,
        workbook.ModifyConnectionInput,
        {"datasource_name": "Sales", "filename": "C:/Users/alice/data/b.csv"},
        prepare=_federated_sales,
        expect=("Modified connection of 'Sales': filename 'a.csv' → 'b.csv'.",),
        absent=("alice", "Users"),
    ),
    ReplyCase(
        "save_workbook-backup",
        workbook.tableau_save_workbook,
        workbook.SaveWorkbookInput,
        {},
        setup=(
            (
                field_properties.tableau_set_field_properties,
                field_properties.SetFieldPropertiesInput,
                {"field_name": "Profit Ratio", "hidden": True},
            ),
        ),
        expect=("Workbook saved. Backup: case.twb.",),
        absent=("/", "\\"),
    ),
    ReplyCase(
        "save_workbook-no_backup",
        workbook.tableau_save_workbook,
        workbook.SaveWorkbookInput,
        {"create_backup": False},
        setup=(
            (
                field_properties.tableau_set_field_properties,
                field_properties.SetFieldPropertiesInput,
                {"field_name": "Profit Ratio", "hidden": True},
            ),
        ),
        expect=("Workbook saved.",),
        absent=("Backup",),
    ),
]
