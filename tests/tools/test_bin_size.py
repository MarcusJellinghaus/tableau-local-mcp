"""modify_field(bin_size=…): change the size of a bin field."""

from collections.abc import Sequence
from pathlib import Path

import pytest
from group_samples import (
    Errors,
    Run,
    Write,
    assert_copies_equal,
    assert_valid,
    columns_of,
    xml_text,
)
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.schema_case import BASE_TWB
from set_samples import cached, set_group, with_sales

from tableau_local_mcp.tools import field_properties as fp

_NAME = "Amount (bin)"
_REF = "[federated.sales].[none:Amount (bin):ok]"
_PARAMETER = (
    "<datasource hasconnection='false' inline='true' name='Parameters'>"
    "<column caption='Step' datatype='integer' name='[Parameter 1]' "
    "param-domain-type='any' role='measure' type='quantitative' value='10'>"
    "<calculation class='tableau' formula='10' /></column></datasource>"
)


def _bin(size: str = "size='500' ") -> str:
    return (
        f"<column caption='{_NAME}' datatype='integer' name='[{_NAME}]' "
        "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
        f"formula='[Amount]' peg='0' {size}/></column>"
    )


_INSTANCE = (
    f"<column-instance column='[{_NAME}]' derivation='None' "
    f"name='[none:{_NAME}:ok]' pivot='key' type='ordinal' />"
)
_FILTER = (
    f"<filter class='categorical' column='{_REF}'>"
    f"<groupfilter function='member' level='[none:{_NAME}:ok]' member='1' />"
    "</filter>"
)
_SHEET_NOTE = (
    "Sheet filters keep their bin numbers and now show other bins: 'Sheet 1'."
    " Set them again with add_worksheet_filter."
)
_COLOURS = (
    f"<style-rule element='mark'><encoding attr='color' field='{_REF}' "
    "type='palette'><map to='#4e79a7'><bucket>500</bucket></map>"
    "</encoding></style-rule>"
)
_SORT = (
    f"<manual-sort column='{_REF}' direction='ASC'><dictionary>"
    "<bucket>500</bucket></dictionary></manual-sort>"
)


def _used(*extra: str) -> str:
    """The bin on Rows of Sheet 1, as filter and colour, with a copy on the sheet."""
    twb = with_sales(_bin(), *extra, twb=BASE_TWB)
    end = "          </datasource-dependencies>\n"
    assert end in twb
    twb = twb.replace(end, f"{_bin()}{_INSTANCE}{end}{_FILTER}", 1)
    twb = twb.replace("<style />", f"<style>{_COLOURS}</style>", 1)
    return twb.replace("<rows />", f"<rows>{_REF}</rows>", 1)


def _size(run_tool: Run, path: Path, size: float, field: str = _NAME) -> str:
    return run_tool(
        fp.modify_field,
        fp.SetFieldPropertiesInput,
        file_path=str(path),
        field_name=field,
        bin_size=size,
    )


def _sizes(path: Path) -> Sequence[str | None]:
    """The size of the datasource column, then of its copies."""
    return [
        calc.get("size")
        for column in columns_of(path, _NAME)
        if (calc := column.find("calculation")) is not None
    ]


def _outside_calculations(path: Path) -> str:
    """The workbook's XML without the bin's definitions."""
    root = cached(path).getroot()
    rows = root.findtext(".//worksheet//rows") or ""
    uses = [
        xml_text(elem)
        for tag in ("filter", "style-rule", "column-instance")
        for elem in root.iter(tag)
    ]
    return "".join([rows, *uses])


def test_new_size_keeps_name_and_uses_and_updates_the_copies(
    run_tool: Run, write_twb: Write, schema_errors: Errors
) -> None:
    path = write_twb(_used())
    run_tool(
        fp.modify_field,
        fp.SetFieldPropertiesInput,
        file_path=str(path),
        field_name=_NAME,
        description="Ranges",
    )
    before = _outside_calculations(path)

    reply = _size(run_tool, path, 250)

    assert reply.startswith(f"Changed field '{_NAME}': bin size 500 → 250.")
    assert _sizes(path) == ["250", "250"]
    assert _outside_calculations(path) == before
    column = columns_of(path, _NAME)[0]
    assert column.get("caption") == _NAME
    assert column.find("desc") is not None
    assert_copies_equal(path, _NAME)
    assert_valid(path, schema_errors)


def test_places_with_old_bin_values_are_named(run_tool: Run, write_twb: Write) -> None:
    sets = set_group(
        "S",
        f"<groupfilter function='member' level='[{_NAME}]' member='500' />",
    )
    path = write_twb(_used(sets).replace(_FILTER, _FILTER + _SORT, 1))

    reply = _size(run_tool, path, 250)

    assert reply == (
        f"Changed field '{_NAME}': bin size 500 → 250. {_SHEET_NOTE} Still list old"
        " bin values: set 'S', sheet 'Sheet 1' (sort), sheet 'Sheet 1' (colour)."
    )
    assert _outside_calculations(path).count("500") == 1


def _filters(path: Path) -> list[str]:
    return [xml_text(elem) for elem in etree.parse(path).getroot().iter("filter")]


@pytest.mark.parametrize(
    ("old", "new", "note"),
    [
        pytest.param("", "", f"{_SHEET_NOTE} ", id="sheet-filter"),
        pytest.param(
            "<filter ",
            "<filter filter-group='2' ",
            f"{_SHEET_NOTE} For a shared filter, name all its sheets in"
            " shared_worksheet_names. ",
            id="shared-filter",
        ),
        pytest.param("member='1'", "member='%null%'", "", id="only-null"),
    ],
)
def test_sheet_filters_are_named_apart_and_kept(
    run_tool: Run, write_twb: Write, old: str, new: str, note: str
) -> None:
    path = write_twb(_used().replace(_FILTER, _FILTER.replace(old, new), 1))
    before = _filters(path)

    reply = _size(run_tool, path, 250)

    assert reply == (
        f"Changed field '{_NAME}': bin size 500 → 250. {note}Still list old bin"
        " values: sheet 'Sheet 1' (colour)."
    )
    assert _filters(path) == before


def test_a_filter_on_an_aggregate_of_the_bin_still_lists_old_values(
    run_tool: Run, write_twb: Write
) -> None:
    aggregated = _FILTER.replace(f"[none:{_NAME}:ok]", f"[min:{_NAME}:qk]")
    path = write_twb(_used().replace(_FILTER, aggregated, 1))

    reply = _size(run_tool, path, 250)

    assert reply == (
        f"Changed field '{_NAME}': bin size 500 → 250. Still list old bin values:"
        " sheet 'Sheet 1' (filter), sheet 'Sheet 1' (colour)."
    )


def test_an_action_filter_with_bin_members_still_lists_old_values(
    run_tool: Run, write_twb: Write
) -> None:
    action = (
        "<filter class='categorical' column='[federated.sales].[Action (Amount (bin))]'>"
        "<groupfilter function='crossjoin'>"
        f"<groupfilter function='member' level='[none:{_NAME}:ok]' member='1' />"
        "</groupfilter></filter>"
    )
    path = write_twb(_used().replace(_FILTER, action, 1))

    reply = _size(run_tool, path, 250)

    assert reply == (
        f"Changed field '{_NAME}': bin size 500 → 250. Still list old bin values:"
        " sheet 'Sheet 1' (filter), sheet 'Sheet 1' (colour)."
    )


@pytest.mark.parametrize(
    ("size", "stored"), [(0.25, "0.25"), (250.0, "250"), (2.5, "2.5")]
)
def test_whole_numbers_are_written_without_decimals(
    run_tool: Run, write_twb: Write, size: float, stored: str
) -> None:
    path = write_twb(with_sales(_bin(), twb=BASE_TWB))

    reply = _size(run_tool, path, size)

    assert reply == f"Changed field '{_NAME}': bin size 500 → {stored}."
    assert _sizes(path) == [stored]


def test_a_bin_without_size_gets_one(run_tool: Run, write_twb: Write) -> None:
    path = write_twb(with_sales(_bin(""), twb=BASE_TWB))

    reply = _size(run_tool, path, 250)

    assert reply == f"Changed field '{_NAME}': bin size (not set) → 250."
    assert _sizes(path) == ["250"]


def test_unchanged_size_names_no_places(run_tool: Run, write_twb: Write) -> None:
    path = write_twb(_used())

    reply = _size(run_tool, path, 500)

    assert reply == f"Changed field '{_NAME}': bin size 500 (unchanged)."


@pytest.mark.parametrize(
    ("field", "size", "error"),
    [
        pytest.param(
            "Amount",
            10,
            "^'Amount' is not a bin. list_fields shows the bins.$",
            id="no-calculation",
        ),
        pytest.param(_NAME, float("inf"), "finite number", id="infinite"),
        pytest.param(
            "Param bin",
            10,
            "^The size of 'Param bin' is the parameter 'Step'; change it with"
            " modify_parameter.$",
            id="parameter",
        ),
    ],
)
def test_refusals_change_nothing(
    run_tool: Run, write_twb: Write, field: str, size: float, error: str
) -> None:
    by_parameter = _bin("size-parameter='[Parameters].[Parameter 1]' ").replace(
        _NAME, "Param bin"
    )
    twb = with_sales(_bin(), by_parameter, twb=BASE_TWB)
    marker = "<datasources>\n"
    assert marker in twb
    path = write_twb(twb.replace(marker, f"{marker}{_PARAMETER}", 1))
    before = path.read_bytes()

    with pytest.raises(ToolFailure, match=error):
        _size(run_tool, path, size, field)

    assert path.read_bytes() == before
    assert _sizes(path) == ["500"]


@pytest.mark.parametrize("size", [0, -1, float("nan")])
def test_size_must_be_positive(size: float) -> None:
    with pytest.raises(ValidationError):
        fp.SetFieldPropertiesInput.model_validate(
            {"file_path": "wb.twb", "field_name": _NAME, "bin_size": size}
        )
