"""modify_group: members are written as the source field stores them."""

import pytest
from group_samples import Run, Write, group_column, grouped
from group_samples import change_group as _change
from group_samples import columns_of as _columns


@pytest.mark.parametrize(
    ("datatype", "old", "new", "written"),
    [
        pytest.param("integer", "1", "2", "2", id="number"),
        pytest.param("date", "#2024-01-01#", "2024-01-02", "#2024-01-02#", id="date"),
        pytest.param("integer", "1", "%null%", "%null%", id="null-number"),
        pytest.param(
            "string", "&quot;a&quot;", "%null%", "%null%", id="null-of-a-string"
        ),
    ],
)
def test_members_are_written_as_the_source_field_stores_them(
    run_tool: Run, write_twb: Write, datatype: str, old: str, new: str, written: str
) -> None:
    source = (
        f"<column caption='Code' datatype='{datatype}' name='[Code]' "
        "role='dimension' type='ordinal' />"
    )
    plain = group_column(
        "Plain",
        "Code",
        f"<bin value='&quot;A&quot;'><value>{old}</value></bin>",
    )
    path = write_twb(grouped(columns=(source, plain), sets=()))

    def stored() -> list[str | None]:
        column = _columns(path, "Plain")[0]
        return [v.text for v in column.iterfind("calculation/bin/value")]

    first = [old.replace("&quot;", '"')]
    _change(run_tool, path, field_name="Plain", move_members={"A": [new]})
    assert stored() == [*first, written]

    _change(run_tool, path, field_name="Plain", remove_members=[new])
    assert stored() == first
