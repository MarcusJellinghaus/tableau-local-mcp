"""Reply cases of the field and datasource tools and of save_workbook."""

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
        field_organization.modify_folder,
        field_organization.OrganizeFoldersInput,
        {"folder_name": name, "field_names": fields},
    )


def _hierarchy(name: str, fields: list[str]) -> Call:
    """Return the setup call that sets a hierarchy of Sales to the given fields."""
    return (
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {"hierarchy_name": name, "field_names": fields},
    )


def _encode_internal_name(reply: str) -> Call:
    """Return a call that puts the field named in the reply by internal name on color."""
    match = re.search(r"\((\[[^\]]+\])\)", reply)
    assert match, reply
    return (
        encodings.add_mark_property,
        encodings.AddEncodingInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color", "field_name": match[1]},
    )


REPLY_CASES_FIELDS = [
    ReplyCase(
        "modify_field-rename_reply",
        field_properties.modify_field,
        field_properties.SetFieldPropertiesInput,
        {"field_name": "Region", "new_name": "Area", "geographic_role": "State"},
        setup=(_URL_ACTION,),
        expect=(
            "Changed field 'Region': name 'Region' → 'Area',"
            " geographic role (not set) → state."
            " Also updated: 1 sheet copy, action 'U'.",
        ),
        absent=("saved", "example.com"),
    ),
    ReplyCase(
        "modify_field-role_reply",
        field_properties.modify_field,
        field_properties.SetFieldPropertiesInput,
        {"field_name": "Amount", "role": "dimension"},
        expect=("Changed field 'Amount': role measure → dimension.",),
        absent=("saved",),
    ),
    ReplyCase(
        "add_alias-no_alias_to_remove",
        field_organization.add_alias,
        field_organization.AddAliasInput,
        {"field_name": "Region", "aliases": {"East": "E", "North": "North"}},
        expect=("Updated aliases of 'Region'. No alias to remove: 'North'.",),
        absent=("'E'", "saved"),
    ),
    ReplyCase(
        "modify_folder-left_and_moved",
        field_organization.modify_folder,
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
        "modify_hierarchy-moved",
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {"hierarchy_name": "Geo", "field_names": ["Region", "Order Date"]},
        setup=(
            _folder("Old", ["Region"]),
            _hierarchy("Dates", ["Order Date"]),
        ),
        expect=(
            "Set hierarchy 'Geo'.",
            "Moved from folder 'Old': Region.",
            "Moved from hierarchy 'Dates': Order Date.",
            "Removed hierarchy 'Dates': it has no field left.",
        ),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_hierarchy-removed",
        field_organization.modify_hierarchy,
        field_organization.ModifyHierarchyInput,
        {"hierarchy_name": "Geo", "field_names": []},
        setup=(_hierarchy("Geo", ["Region"]),),
        expect=("Removed hierarchy 'Geo'.",),
        absent=("saved", "Region"),
    ),
    ReplyCase(
        "modify_data_source-references",
        workbook.modify_data_source,
        workbook.SetDatasourceCaptionInput,
        {"data_source_name": "Sales", "new_name": "Revenue"},
        expect=("Renamed datasource 'Sales' → 'Revenue', 2 references updated.",),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_data_source-no_references",
        workbook.modify_data_source,
        workbook.SetDatasourceCaptionInput,
        {"data_source_name": "Targets", "new_name": "Goals"},
        prepare=lambda _: COPIES_TWB,
        expect=("Renamed datasource 'Targets' → 'Goals', no references updated.",),
    ),
    ReplyCase(
        "modify_connection-username_hidden",
        workbook.modify_connection,
        workbook.ModifyConnectionInput,
        {"data_source_name": "Sales", "username": "alice", "server": "db1"},
        prepare=_federated_sales,
        expect=(
            "Modified connection of 'Sales': server (not set) → 'db1', "
            "username changed.",
        ),
        absent=("alice", "saved"),
    ),
    ReplyCase(
        "modify_connection-absolute_path",
        workbook.modify_connection,
        workbook.ModifyConnectionInput,
        {"data_source_name": "Sales", "file_name": "C:/Users/alice/data/b.csv"},
        prepare=_federated_sales,
        expect=("Modified connection of 'Sales': filename 'a.csv' → 'b.csv'.",),
        absent=("alice", "Users"),
    ),
    ReplyCase(
        "save_workbook-backup",
        workbook.save_workbook,
        workbook.SaveWorkbookInput,
        {},
        setup=(
            (
                field_properties.modify_field,
                field_properties.SetFieldPropertiesInput,
                {"field_name": "Profit Ratio", "hidden": True},
            ),
        ),
        expect=("Workbook saved. Backup: case.twb.",),
        absent=("/", "\\"),
    ),
    ReplyCase(
        "save_workbook-no_backup",
        workbook.save_workbook,
        workbook.SaveWorkbookInput,
        {"create_backup": False},
        setup=(
            (
                field_properties.modify_field,
                field_properties.SetFieldPropertiesInput,
                {"field_name": "Profit Ratio", "hidden": True},
            ),
        ),
        expect=("Workbook saved.",),
        absent=("Backup",),
    ),
]
