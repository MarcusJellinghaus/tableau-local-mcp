"""modify_group: rename and remove the labels of a group, wherever they are named."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from group_samples import (
    CALC,
    COLOURS,
    DEVICES,
    SECTOR,
    SHARED,
    SIZE,
    SORT,
    categorical,
    excluding,
    group_bin,
    group_column,
    grouped,
    member,
    union,
)
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import cached, set_group

from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools import groups_bins

Run = Callable[..., str]
Write = Callable[[str], Path]
Errors = Callable[[Path], list[str]]

_COPIES = (DEVICES, SECTOR, SIZE)


def _used(**parts: Any) -> str:
    """The group used on Sheet 1 as filter, sort and colour, with copies."""
    defaults: dict[str, Any] = {
        "sheet_filters": categorical(union("Gadgets", "Toys")),
        "sort": SORT,
        "colours": COLOURS,
        "copies": _COPIES,
    }
    return grouped(**{**defaults, **parts})


def _change(run_tool: Run, path: Path, **args: Any) -> str:
    return run_tool(
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        file_path=str(path),
        **{"field_name": "Devices", **args},
    )


def _assert_valid(path: Path, schema_errors: Errors) -> None:
    assert schema_errors(path) == []
    assert [f.text for f in check_root(cached(path).getroot())] == []


def _xml(elem: etree._Element) -> str:
    return "".join(etree.tostring(elem, encoding="unicode").split())


def _columns(path: Path, name: str) -> list[etree._Element]:
    """The datasource column of a group, then its copies."""
    found = cached(path).getroot().xpath(f"//column[@name='[{name}]'][calculation]")
    assert isinstance(found, list)
    return [c for c in found if isinstance(c, etree._Element)]


def _assert_copies_equal(path: Path, name: str) -> None:
    first, *copies = _columns(path, name)
    assert copies
    for copy in copies:
        for tag in ("calculation", "aliases"):
            mine, theirs = first.find(tag), copy.find(tag)
            assert (mine is None) == (theirs is None)
            if mine is not None and theirs is not None:
                assert _xml(mine) == _xml(theirs)


def _bins(path: Path, name: str) -> dict[str, list[str]]:
    return {
        b.get("value", "").strip('"'): [(v.text or "").strip('"') for v in b]
        for b in _columns(path, name)[0].iterfind("calculation/bin")
    }


def _members(path: Path, xpath: str) -> list[str]:
    return [
        gf.get("member", "").strip('"')
        for gf in cached(path).getroot().iterfind(f"{xpath}//groupfilter[@member]")
    ]


def _buckets(path: Path, xpath: str) -> list[str]:
    return [(b.text or "").strip('"') for b in cached(path).getroot().iterfind(xpath)]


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
        pytest.param(grouped(), {}, "Give rename_groups or remove_groups", id="none"),
        pytest.param(
            grouped(),
            {"rename_groups": {}, "remove_groups": []},
            "Give rename_groups or remove_groups",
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
