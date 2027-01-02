"""Reply cases of the calculated field, parameter, group, bin and set tools."""

import re

from schema_cases.reply_cases_fields import _encode_internal_name
from schema_cases.schema_case import Call, ReplyCase, _replace_once

from tableau_local_mcp.tools import (
    calc_fields,
    field_properties,
    groups_bins,
    mark_properties,
    parameters,
    sets,
)

# A datasource without physical fields, as a published one: its formulas aren't checked
_PUBLISHED = """
    <datasource caption='Published' inline='true' name='sqlproxy.pub' version='26.3'>
      <column caption='Profit' datatype='real' name='[Calculation_9]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='1' />
      </column>
    </datasource>
  </datasources>"""


def _with_published(twb: str) -> str:
    """Return the workbook text with the datasource Published added."""
    return _replace_once(twb, "\n  </datasources>", _PUBLISHED)


def _formula_with_parameter(reply: str) -> Call:
    """Return a call that adds a calculated field using the parameter named in the reply."""
    match = re.search(r"\((\[[^\]]+\])\)", reply)
    assert match, reply
    return (
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Scaled", "formula": f"[Amount] * [Parameters].{match[1]}"},
    )


def _encode_named(reply: str) -> Call:
    """Return a call that puts the field named first in the reply on color."""
    match = re.search(r"'([^']+)'", reply)
    assert match, reply
    return (
        mark_properties.add_mark_property,
        mark_properties.AddMarkPropertyInput,
        {"worksheet_name": "Sheet 1", "mark_property": "color", "field_name": match[1]},
    )


def _modify_named_set(reply: str) -> Call:
    """Return a call that adds a member to the set named in the reply."""
    match = re.search(r"'([^']+)'", reply)
    assert match, reply
    return (
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": match[1], "add_members": ["North"]},
    )


_MANUAL_SET: Call = (
    sets.add_set,
    sets.AddSetInput,
    {"set_name": "S", "field_name": "Region", "members": ["East", "West"]},
)

REPLY_CASES_CALCS = [
    ReplyCase(
        "add_calculated_field-internal_name",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {"field_name": "Double", "formula": "[Amount] * 2"},
        expect=("Added calculated field 'Double' ([Calculation_Double]).",),
        absent=("[Amount] * 2", "real", "Sales", "saved"),
        then=_encode_internal_name,
    ),
    ReplyCase(
        "add_calculated_field-warning",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {
            "data_source_name": "Published",
            "field_name": "Twice",
            "formula": "[Profit] * [Sales]",
        },
        prepare=_with_published,
        expect=(
            "Added calculated field 'Twice' ([Calculation_Twice]). Warning: Not "
            "checked, because their datasource lists no fields: [Sales]. They are "
            "written as given.",
        ),
        absent=("\n", "**"),
    ),
    ReplyCase(
        "add_calculated_field-compute_using_warning",
        calc_fields.add_calculated_field,
        calc_fields.AddCalculatedFieldInput,
        {
            "field_name": "Double",
            "formula": "[Amount] * 2",
            "compute_using": ["Region"],
        },
        expect=(
            "Added calculated field 'Double' ([Calculation_Double]). Warning: "
            "compute_using has no effect unless the formula, or a field it uses, is "
            "a table calculation.",
        ),
        absent=("\n", "saved"),
    ),
    ReplyCase(
        "modify_calculated_field-old_formula_and_type",
        calc_fields.modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {
            "field_name": "Profit Ratio",
            "formula": "INT(SUM([Amount]))",
            "data_type": "integer",
        },
        expect=(
            "Changed calculated field 'Profit Ratio'. Old formula: SUM([Amount]). "
            "Type: real → integer.",
        ),
        absent=("INT(", "saved"),
    ),
    ReplyCase(
        "modify_calculated_field-same_type",
        calc_fields.modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {"field_name": "Profit Ratio", "formula": "AVG([Amount])"},
        expect=(
            "Changed calculated field 'Profit Ratio'. Old formula: SUM([Amount]).",
        ),
        absent=("Type", "AVG("),
    ),
    ReplyCase(
        "modify_calculated_field-compute_using_alone",
        calc_fields.modify_calculated_field,
        calc_fields.ModifyCalculatedFieldInput,
        {"field_name": "Profit Ratio", "compute_using": ["Region"]},
        expect=(
            "Changed calculated field 'Profit Ratio'. Compute using set: Region. "
            "Warning: compute_using has no effect unless the formula, or a field it "
            "uses, is a table calculation.",
        ),
        absent=("Old formula", "saved"),
    ),
    ReplyCase(
        "add_parameter-internal_name",
        parameters.add_parameter,
        parameters.AddParameterInput,
        {"parameter_name": "Limit", "data_type": "integer", "current_value": "5"},
        expect=("Added parameter 'Limit' ([Parameter 2]).",),
        absent=("integer", "range", "saved"),
        then=_formula_with_parameter,
    ),
    ReplyCase(
        "modify_parameter-name_only",
        parameters.modify_parameter,
        parameters.ModifyParameterInput,
        {"parameter_name": "threshold", "current_value": "42"},
        expect=("Modified parameter 'Threshold'.",),
        absent=("42", "saved"),
    ),
    ReplyCase(
        "add_bin-generated_name",
        groups_bins.add_bin,
        groups_bins.AddBinInput,
        {"field_name": "amount", "bin_size": 100},
        expect=("Added bin 'Amount (bin)'.",),
        absent=("100", "saved"),
        then=_encode_named,
    ),
    ReplyCase(
        "modify_field-bin_size_reply",
        field_properties.modify_field,
        field_properties.ModifyFieldInput,
        {"field_name": "Amount (bin)", "bin_size": 250},
        setup=(
            (
                groups_bins.add_bin,
                groups_bins.AddBinInput,
                {"field_name": "Amount", "bin_size": 500},
            ),
        ),
        expect=("Changed field 'Amount (bin)': bin size 500 → 250.",),
        absent=("Still list", "saved"),
    ),
    ReplyCase(
        "add_group-name",
        groups_bins.add_group,
        groups_bins.AddGroupInput,
        {"group_name": "G", "field_name": "Region", "groups": {"N": ["North"]}},
        expect=("Added group 'G'.",),
        absent=("North", "saved"),
        then=_encode_named,
    ),
    ReplyCase(
        "modify_group-renamed",
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        {"field_name": "g", "rename_groups": {"N": "Up"}},
        setup=(
            (
                groups_bins.add_group,
                groups_bins.AddGroupInput,
                {
                    "group_name": "G",
                    "field_name": "Region",
                    "groups": {"N": ["North"]},
                },
            ),
        ),
        expect=("Changed group 'G'.",),
        absent=("North", "saved"),
    ),
    ReplyCase(
        "modify_group-moved",
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        {"field_name": "G", "move_members": {"Up": ["North"]}},
        setup=(
            (
                groups_bins.add_group,
                groups_bins.AddGroupInput,
                {
                    "group_name": "G",
                    "field_name": "Region",
                    "groups": {"N": ["North", "South"]},
                },
            ),
        ),
        expect=("Changed group 'G'.", "Moved from N: North."),
        absent=("South", "saved"),
    ),
    ReplyCase(
        "add_set-name",
        sets.add_set,
        sets.AddSetInput,
        {"set_name": "S", "field_name": "Region", "members": ["East", "West"]},
        expect=("Added set 'S'.",),
        absent=("East", "saved"),
        then=_modify_named_set,
    ),
    ReplyCase(
        "modify_set-added_and_removed",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "s", "add_members": ["North"], "remove_members": ["East"]},
        setup=(_MANUAL_SET,),
        expect=("Modified set 'S': added North; removed East; now 2 members.",),
        absent=("\n", "saved"),
    ),
    ReplyCase(
        "modify_set-already_held",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "S", "add_members": ["North", "East"]},
        setup=(_MANUAL_SET,),
        expect=("Modified set 'S': added North; already held East; now 3 members.",),
    ),
    ReplyCase(
        "modify_set-no_change",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "S", "add_members": ["East"]},
        setup=(_MANUAL_SET,),
        expect=("No change: set 'S' already holds East.",),
        absent=("saved",),
    ),
    ReplyCase(
        "modify_set-same_members",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "S", "members": ["West", "East"]},
        setup=(_MANUAL_SET,),
        expect=("No change: set 'S' already has these members.",),
    ),
    ReplyCase(
        "modify_set-top_n_no_change",
        sets.modify_set,
        sets.ModifySetInput,
        {"set_name": "Top", "top_n": 5},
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
        expect=("No change: set 'Top' already has these values.",),
    ),
]
