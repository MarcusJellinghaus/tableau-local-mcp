"""modify_group: change the labels and members of a group.

A renamed or removed label is followed wherever it is named.
"""

from typing import Any

import pytest
from group_samples import (
    CALC,
    COLOURS,
    DEVICES,
    SHARED,
    SORT,
    Errors,
    Run,
    Write,
    categorical,
    excluding,
    group_bin,
    group_column,
    grouped,
    member,
    union,
)
from group_samples import assert_copies_equal as _assert_copies_equal
from group_samples import assert_valid as _assert_valid
from group_samples import bins_of as _bins
from group_samples import buckets_of as _buckets
from group_samples import change_group as _change
from group_samples import columns_of as _columns
from group_samples import members_of as _members
from group_samples import used_group as _used
from group_samples import xml_text as _xml
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import cached, set_group


def test_rename_follows_into_every_place(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    own_filter = categorical(member("Gadgets"), column="[Devices]")
    path = write_twb(_used(datasource_filter=own_filter))

    reply = _change(run_tool, path, rename_groups={"Gadgets": "Gear"})

    assert reply == "Changed group 'Devices'."
    assert list(_bins(path, "Devices")) == ["Gear", "Toys"]
    assert _members(path, ".//worksheet//filter") == ["Gear", "Toys"]
    assert _members(path, ".//datasource/filter") == ["Gear"]
    assert _members(path, ".//datasource/group") == ["Gear", "Toys"]
    assert _buckets(path, ".//encoding/map/bucket") == ["Gear", "Toys"]
    assert _buckets(path, ".//manual-sort//bucket") == ["Gear", "Toys"]
    assert _bins(path, "Sector")["Tech"] == ["Gear"]
    column = _columns(path, "Devices")[0]
    alias = column.find("aliases/alias")
    assert alias is not None
    assert alias.get("key") == '"Gear"'
    renamed, untouched = column.findall("calculation/bin")
    assert renamed.get("default-name") == "false"
    assert untouched.get("default-name") is None
    _assert_copies_equal(path, "Devices")
    _assert_copies_equal(path, "Sector")
    _assert_valid(path, schema_errors)


def test_remove_cleans_up_every_place_and_cascades(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    own_filter = categorical(union("Gadgets", "Toys"), column="[Devices]")
    path = write_twb(_used(datasource_filter=own_filter))

    reply = _change(run_tool, path, remove_groups=["Gadgets"])

    assert reply.startswith("Changed group 'Devices'. Cleaned up 'Gadgets' in: ")
    for owner in ("set 'S'", "sheet 'Sheet 1'", "data source 'Sales'", "group 'Size'"):
        assert owner in reply
    assert reply.endswith(
        "Removed empty group(s) of 'Sector': Tech. "
        "Removed empty group(s) of 'Size': Big."
    )
    assert list(_bins(path, "Devices")) == ["Toys"]
    assert _members(path, ".//worksheet//filter") == ["Toys"]
    assert _members(path, ".//datasource/filter") == ["Toys"]
    assert _members(path, ".//datasource/group") == ["Toys"]
    assert _buckets(path, ".//encoding/map/bucket") == ["Toys"]
    assert _buckets(path, ".//manual-sort//bucket") == ["Toys"]
    assert _columns(path, "Devices")[0].find("aliases") is None
    assert _bins(path, "Sector") == {"Leisure": ["Toys", "Other"]}
    assert _bins(path, "Size") == {"Small": ["Leisure"]}
    for name in ("Devices", "Sector", "Size"):
        _assert_copies_equal(path, name)
    _assert_valid(path, schema_errors)


def test_renaming_a_nested_value_updates_the_nested_copies(
    run_tool: Run, write_twb: Write
) -> None:
    path = write_twb(_used())

    _change(run_tool, path, field_name="Sector", rename_groups={"Tech": "IT"})

    assert _bins(path, "Size")["Big"] == ["IT"]
    _assert_copies_equal(path, "Sector")
    _assert_copies_equal(path, "Size")


def test_the_last_labels_of_a_sort_and_colours_drop_them(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(grouped(sets=(), sort=SORT, colours=COLOURS))

    _change(run_tool, path, remove_groups=["Gadgets", "Toys"])

    root = cached(path).getroot()
    assert root.find(".//manual-sort") is None
    assert root.find(".//encoding/map") is None
    _assert_valid(path, schema_errors)


@pytest.mark.parametrize(
    "excluded",
    [
        pytest.param(member("Gadgets"), id="member"),
        pytest.param(union("Gadgets"), id="union"),
    ],
)
def test_an_exclude_filter_of_that_label_becomes_all_values(
    run_tool: Run, write_twb: Write, schema_errors: Errors, excluded: str
) -> None:
    path = write_twb(grouped(sheet_filters=categorical(excluding(excluded))))

    _change(run_tool, path, remove_groups=["Gadgets"])

    filt = cached(path).getroot().find(".//worksheet//filter")
    assert filt is not None
    [gf] = filt.findall("groupfilter")
    assert gf.get("function") == "level-members"
    assert gf.get("{http://www.tableausoftware.com/xml/user}ui-enumeration") == "all"
    _assert_valid(path, schema_errors)


def test_filters_of_one_filter_group_stay_equal(
    run_tool: Run, write_twb: Write
) -> None:
    shared = categorical(union("Gadgets", "Toys"), " filter-group='2'")
    twb = grouped(sheet_filters=shared)
    twb = twb.replace(
        "<aggregation value='true' />\n        </view>\n        <style />\n        "
        "<panes>\n          <pane selection-relaxation-option='selection-relaxation-"
        "disallow'>\n            <view>\n              <breakdown value='auto' />\n"
        "            </view>\n            <mark class='Automatic' />\n            "
        "<encodings />",
        f"{shared}<aggregation value='true' />\n        </view>\n        <style />\n"
        "        <panes>\n          <pane selection-relaxation-option='selection-"
        "relaxation-disallow'>\n            <view>\n              <breakdown "
        "value='auto' />\n            </view>\n            <mark class='Automatic' />"
        "\n            <encodings />",
    )
    path = write_twb(twb)

    _change(run_tool, path, remove_groups=["Gadgets"])

    first, second = cached(path).getroot().findall(".//worksheet//filter")
    assert _xml(first) == _xml(second)
    assert _members(path, ".//worksheet//filter") == ["Toys", "Toys"]


_RANGE = (
    "<groupfilter function='range' level='[Devices]' from='&quot;Gadgets&quot;' "
    "to='&quot;Toys&quot;' />"
)


@pytest.mark.parametrize(
    ("twb", "args", "message"),
    [
        pytest.param(
            grouped(sheet_filters=categorical(_RANGE)),
            {"rename_groups": {"Toys": "Play"}},
            "A range in sheet 'Sheet 1' ends at 'Toys'",
            id="range-rename",
        ),
        pytest.param(
            grouped(sheet_filters=categorical(_RANGE)),
            {"remove_groups": ["Gadgets"]},
            "A range in sheet 'Sheet 1' ends at 'Gadgets'",
            id="range-remove",
        ),
        pytest.param(
            grouped(sheet_filters=categorical(member("Gadgets"))),
            {"remove_groups": ["Gadgets"]},
            "The filter of sheet 'Sheet 1' shows only 'Gadgets'",
            id="single",
        ),
        pytest.param(
            grouped(sets=(), shared=SHARED),
            {"remove_groups": ["Gadgets", "Toys"]},
            "The filter of shared filter shows only",
            id="union",
        ),
        pytest.param(
            grouped(sets=(set_group("Only", union("Gadgets")),)),
            {"remove_groups": ["Gadgets"]},
            "Set 'Only' would be empty without 'Gadgets'",
            id="set",
        ),
        pytest.param(grouped(), {}, "Give rename_groups, remove_groups", id="none"),
        pytest.param(
            grouped(),
            {"rename_groups": {}, "remove_groups": []},
            "Give rename_groups, remove_groups",
            id="empty",
        ),
        pytest.param(
            grouped(),
            {"remove_groups": ["Nope"]},
            "No group 'Nope' in 'Devices'. Groups: Gadgets, Toys, Other",
            id="unknown-remove",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Nope": "Gear"}},
            "No group 'Nope'",
            id="unknown-rename",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Gadgets": " "}},
            "can't be blank",
            id="blank",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Gadgets": "Toys"}},
            "A group 'Toys' already exists",
            id="existing",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Gadgets": "Other"}},
            "A group 'Other' already exists",
            id="existing-other",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Gadgets": "Gear", "Toys": "Gear"}},
            "can't both be renamed to 'Gear'",
            id="one-name",
        ),
        pytest.param(
            grouped(),
            {"rename_groups": {"Gadgets": "Gear"}, "remove_groups": ["Gadgets"]},
            "can't be both renamed and removed",
            id="rename-and-remove",
        ),
        pytest.param(
            grouped(),
            {"field_name": "Product", "remove_groups": ["Gadgets"]},
            "'Product' is not a group",
            id="no-group",
        ),
        pytest.param(
            grouped(),
            {"field_name": "Nope", "remove_groups": ["Gadgets"]},
            "Field 'Nope' not found",
            id="no-field",
        ),
    ],
)
def test_refusals_leave_the_workbook_unchanged(
    run_tool: Run, write_twb: Write, twb: str, args: dict[str, Any], message: str
) -> None:
    path = write_twb(twb)
    with pytest.raises(ToolFailure, match="not found"):
        _change(run_tool, path, field_name="unknown", remove_groups=["x"])
    before = etree.tostring(cached(path))

    with pytest.raises(ToolFailure) as error:
        _change(run_tool, path, **args)

    assert message in str(error.value)
    assert etree.tostring(cached(path)) == before


def test_formulas_are_named_and_not_rewritten(run_tool: Run, write_twb: Write) -> None:
    path = write_twb(grouped(columns=(DEVICES, CALC)))

    reply = _change(run_tool, path, rename_groups={"Gadgets": "Gear"})

    assert reply.endswith("Formulas that still name 'Gadgets': Is Gadget.")
    calc = cached(path).getroot().find(".//column[@name='[Calculation_2]']/calculation")
    assert calc is not None
    assert calc.get("formula") == '[Devices] = "Gadgets"'


@pytest.mark.parametrize(
    ("args", "default"),
    [
        pytest.param({"rename_groups": {"Other": "Rest"}}, '"Rest"', id="rename"),
        pytest.param({"remove_groups": ["Other"]}, None, id="remove"),
    ],
)
def test_other_is_renamed_and_removed(
    run_tool: Run,
    write_twb: Write,
    schema_errors: Errors,
    args: dict[str, Any],
    default: str | None,
) -> None:
    path = write_twb(_used())

    _change(run_tool, path, **args)

    calc = _columns(path, "Devices")[0].find("calculation")
    assert calc is not None
    assert calc.get("default") == default
    assert _bins(path, "Sector")["Leisure"] == (
        ["Toys", "Rest"] if default else ["Toys"]
    )
    _assert_copies_equal(path, "Devices")
    _assert_copies_equal(path, "Sector")
    _assert_valid(path, schema_errors)


def test_a_group_without_uses(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    plain = group_column("Plain", "Product", group_bin("A", "Gizmo"))
    path = write_twb(grouped(columns=(plain,), sets=()))

    reply = _change(run_tool, path, field_name="plain", remove_groups=["A"])

    assert reply == "Changed group 'Plain'."
    assert _bins(path, "Plain") == {}
    _assert_valid(path, schema_errors)


def test_a_move_and_a_removal_keep_the_uses_and_update_the_copies(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())

    reply = _change(
        run_tool, path, move_members={"Toys": ["Gizmo"]}, remove_members=["Kite"]
    )

    assert reply == (
        "Changed group 'Devices'. Moved from Gadgets: Gizmo. Removed from Toys: Kite."
    )
    assert _bins(path, "Devices") == {"Gadgets": ["Widget"], "Toys": ["Gizmo"]}
    assert _members(path, ".//worksheet//filter") == ["Gadgets", "Toys"]
    assert _members(path, ".//datasource/group") == ["Gadgets", "Toys"]
    assert _buckets(path, ".//encoding/map/bucket") == ["Gadgets", "Toys"]
    assert _buckets(path, ".//manual-sort//bucket") == ["Gadgets", "Toys"]
    _assert_copies_equal(path, "Devices")
    _assert_valid(path, schema_errors)


def test_a_move_creates_a_missing_label(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())

    _change(run_tool, path, move_members={"New": ["Gizmo"]})

    assert _bins(path, "Devices") == {
        "Gadgets": ["Widget"],
        "Toys": ["Kite"],
        "New": ["Gizmo"],
    }
    _assert_copies_equal(path, "Devices")
    _assert_valid(path, schema_errors)


def test_a_member_leaves_all_other_labels(run_tool: Run, write_twb: Write) -> None:
    plain = group_column(
        "Plain",
        "Product",
        group_bin("A", "x", "y") + group_bin("B", "x") + group_bin("C", "z"),
    )
    path = write_twb(grouped(columns=(plain,), sets=()))

    reply = _change(run_tool, path, field_name="Plain", move_members={"A": ["x"]})

    assert reply == (
        "Changed group 'Plain'. Moved from B: x. Removed empty group(s): B."
    )
    assert _bins(path, "Plain") == {"A": ["x", "y"], "C": ["z"]}


def test_an_emptied_label_is_cleaned_up_like_a_removed_one(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())

    reply = _change(run_tool, path, move_members={"Gadgets": ["Kite"]})

    assert reply.startswith(
        "Changed group 'Devices'. Moved from Toys: Kite. "
        "Removed empty group(s): Toys. Cleaned up 'Toys' in: "
    )
    assert _bins(path, "Devices") == {"Gadgets": ["Gizmo", "Widget", "Kite"]}
    assert _members(path, ".//worksheet//filter") == ["Gadgets"]
    assert _members(path, ".//datasource/group") == ["Gadgets"]
    assert _buckets(path, ".//encoding/map/bucket") == ["Gadgets"]
    assert _bins(path, "Sector") == {"Tech": ["Gadgets"], "Leisure": ["Other"]}
    for name in ("Devices", "Sector", "Size"):
        _assert_copies_equal(path, name)
    _assert_valid(path, schema_errors)


def test_a_renamed_label_that_is_emptied_is_cleaned_up_by_its_old_name(
    run_tool: Run, write_twb: Write
) -> None:
    path = write_twb(_used())

    _change(run_tool, path, rename_groups={"Toys": "Play"}, remove_members=["Kite"])

    assert list(_bins(path, "Devices")) == ["Gadgets"]
    assert _members(path, ".//worksheet//filter") == ["Gadgets"]


def test_an_empty_label_that_is_not_touched_stays(
    run_tool: Run, write_twb: Write
) -> None:
    plain = group_column("Plain", "Product", group_bin("A", "x") + group_bin("E"))
    path = write_twb(grouped(columns=(plain,), sets=()))

    reply = _change(run_tool, path, field_name="Plain", move_members={"B": ["x"]})

    assert "Removed empty group(s): A." in reply
    assert _bins(path, "Plain") == {"E": [], "B": ["x"]}


def test_a_label_emptied_and_refilled_stays(run_tool: Run, write_twb: Write) -> None:
    path = write_twb(_used())

    reply = _change(
        run_tool, path, move_members={"Gadgets": ["Kite"], "Toys": ["Gizmo"]}
    )

    assert "Removed empty" not in reply
    assert _bins(path, "Devices") == {
        "Gadgets": ["Widget", "Kite"],
        "Toys": ["Gizmo"],
    }
    assert _members(path, ".//worksheet//filter") == ["Gadgets", "Toys"]


def test_a_move_to_other_takes_the_member_out(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())

    reply = _change(run_tool, path, move_members={"Other": ["Gizmo", "Doohickey"]})

    assert reply == (
        "Changed group 'Devices'. Moved from Gadgets: Gizmo. "
        "In no group, nothing changed (shown under Other): Doohickey."
    )
    assert _bins(path, "Devices") == {"Gadgets": ["Widget"], "Toys": ["Kite"]}
    _assert_copies_equal(path, "Devices")
    _assert_valid(path, schema_errors)


def test_a_move_out_of_other(run_tool: Run, write_twb: Write) -> None:
    path = write_twb(_used())

    reply = _change(run_tool, path, move_members={"Toys": ["Doohickey"]})

    assert reply == (
        "Changed group 'Devices'. "
        "Added, was in no group (shown under Other): Doohickey."
    )
    assert _bins(path, "Devices")["Toys"] == ["Kite", "Doohickey"]


def test_the_reply_tells_what_was_in_no_group(run_tool: Run, write_twb: Write) -> None:
    plain = group_column("Plain", "Product", group_bin("A", "x"))
    path = write_twb(grouped(columns=(plain,), sets=()))

    reply = _change(
        run_tool,
        path,
        field_name="Plain",
        move_members={"A": ["Gizmoo"]},
        remove_members=["Nope"],
    )

    assert reply == (
        "Changed group 'Plain'. Added, was in no group: Gizmoo. In no group: Nope."
    )


def test_a_move_into_the_new_name_of_a_rename(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())

    _change(
        run_tool,
        path,
        rename_groups={"Toys": "Play"},
        move_members={"Play": ["Gizmo"]},
    )

    assert _bins(path, "Devices") == {
        "Gadgets": ["Widget"],
        "Play": ["Kite", "Gizmo"],
    }
    assert _members(path, ".//worksheet//filter") == ["Gadgets", "Play"]
    _assert_copies_equal(path, "Devices")
    _assert_valid(path, schema_errors)


def test_a_second_identical_call_changes_nothing(
    run_tool: Run, write_twb: Write
) -> None:
    path = write_twb(_used())
    args: dict[str, Any] = {
        "move_members": {"Gadgets": ["Kite"], "New": ["Gizmo"]},
        "remove_members": ["Widget"],
    }
    _change(run_tool, path, **args)
    before = etree.tostring(cached(path))

    reply = _change(run_tool, path, **args)

    assert reply == "Changed group 'Devices'. In no group: Widget."
    assert etree.tostring(cached(path)) == before


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param(
            {"move_members": {"Toys": ["Gizmo"], "New": ['"Gizmo"']}},
            "'Gizmo' can't be moved to two groups",
            id="two-moves",
        ),
        pytest.param(
            {"move_members": {"Toys": ["Gizmo"]}, "remove_members": ["Gizmo"]},
            "'Gizmo' can't be both moved and removed",
            id="move-and-remove",
        ),
        pytest.param(
            {
                "rename_groups": {"Toys": "Play"},
                "move_members": {"Toys": ["Gizmo"]},
            },
            "'Toys' is being renamed",
            id="old-name",
        ),
        pytest.param(
            {"remove_groups": ["Toys"], "move_members": {"Toys": ["Gizmo"]}},
            "Can't move into 'Toys': it is also removed",
            id="removed-target",
        ),
        pytest.param(
            {"move_members": {" ": ["Gizmo"]}}, "can't be blank", id="blank-target"
        ),
        pytest.param(
            {"move_members": {"Toys": []}, "remove_members": []},
            "Give rename_groups, remove_groups, move_members or remove_members",
            id="empty",
        ),
        pytest.param(
            {"move_members": {"Gadgets": ["Kite"]}},
            "The filter of sheet 'Sheet 1' shows only 'Toys'",
            id="emptied-label-in-use",
        ),
    ],
)
def test_member_refusals_leave_the_workbook_unchanged(
    run_tool: Run, write_twb: Write, args: dict[str, Any], message: str
) -> None:
    path = write_twb(grouped(sheet_filters=categorical(member("Toys"))))
    with pytest.raises(ToolFailure, match="not found"):
        _change(run_tool, path, field_name="unknown", remove_groups=["x"])
    before = etree.tostring(cached(path))

    with pytest.raises(ToolFailure) as error:
        _change(run_tool, path, **args)

    assert message in str(error.value)
    assert etree.tostring(cached(path)) == before
