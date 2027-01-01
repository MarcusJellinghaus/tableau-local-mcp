"""modify_group: labels inside the value tuples of a set on two fields."""

import pytest
from group_samples import Errors, Run, Write, grouped, member
from group_samples import assert_valid as _assert_valid
from group_samples import change_group as _change
from group_samples import members_of as _members
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from set_samples import cached, set_group


def _pairs(*labels: str) -> str:
    """Return the set 'Pairs': a union of (label, Product) tuples."""
    rows = "".join(
        f"<groupfilter function='crossjoin'>{member(label)}"
        f"{member('Kite', level='[Product]')}</groupfilter>"
        for label in labels
    )
    return set_group("Pairs", f"<groupfilter function='union'>{rows}</groupfilter>")


def test_a_removed_label_takes_its_tuples_along(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(grouped(sets=(_pairs("Gadgets", "Toys"),)))

    reply = _change(run_tool, path, remove_groups=["Gadgets"])

    assert "set 'Pairs'" in reply
    assert _members(path, ".//datasource/group") == ["Toys", "Kite"]
    root = cached(path).getroot()
    assert len(root.findall(".//groupfilter[@function='crossjoin']")) == 1
    _assert_valid(path, schema_errors)


def test_a_set_without_another_tuple_is_refused(
    run_tool: Run, write_twb: Write
) -> None:
    path = write_twb(grouped(sets=(_pairs("Gadgets"),)))
    with pytest.raises(ToolFailure, match="not found"):
        _change(run_tool, path, field_name="unknown", remove_groups=["x"])
    before = etree.tostring(cached(path))

    with pytest.raises(ToolFailure, match="Set 'Pairs' would be empty without"):
        _change(run_tool, path, remove_groups=["Gadgets"])

    assert etree.tostring(cached(path)) == before
