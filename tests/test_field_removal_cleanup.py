"""The clean-up after the check: copies, instances and entries of an unused field go."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from removal_samples import (
    MARKS_CARD,
    NAME_DEFAULT_SORT,
    NAME_FIELD,
    NAME_FIELD_INSTANCE,
    NAME_FOLDER,
    NAME_SET,
    NAME_SET_INSTANCE,
    NET_KEY,
    PARAMETERS,
    REGION_DEFAULT_SORT,
    REGION_KEY,
    SALES,
    SPARE,
    SPARE_DEFAULT_SORT,
    SUM_AMOUNT,
    SUM_NET,
    THRESHOLD_COPY,
    Edit,
    book,
    calc,
    colours,
    datasource,
    edits,
    field,
    geo_and_money,
    in_sales,
    in_sheet_1_deps,
    in_sheet_1_style,
    in_window_1,
    net_off_its_sheet,
    net_on_rows,
    number_format,
    sheet_1_parameter_deps,
    threshold_in_story,
    window_highlight,
)
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.field_reading import (
    _FORMATS,
    _chains,
    _field_names,
    _instance_columns,
    _resolve_chain,
)
from tableau_local_mcp.field_removal import _remove_unused
from tableau_local_mcp.field_uses import _find_uses
from tableau_local_mcp.value_places import _DELTAS, _own_datasource
from tableau_local_mcp.workbook_io import _parse_workbook

SchemaErrors = Callable[[Path], list[str]]

_PARSER = etree.XMLParser(remove_blank_text=True)

_THRESHOLD = "[Parameter 1]"


def _xml(root: etree._Element) -> bytes:
    """Return the XML of a tree without the whitespace between elements."""
    return etree.tostring(etree.fromstring(etree.tostring(root), _PARSER))


def _remove(
    root: etree._Element,
    name: str = "[Net]",
    ds_name: str = SALES,
    tag: str | None = None,
) -> str:
    """Remove a field, parameter or set with ``_remove_unused``; return the note."""
    ds = datasource(root, ds_name)
    if tag is None:
        elem = field(root, name, ds_name)
    else:
        found = next((e for e in ds.findall(tag) if e.get("name") == name), None)
        assert found is not None, (tag, name)
        elem = found
    return _remove_unused(root, ds, elem)


def _expected(*steps: Edit, without: str | None = None) -> bytes:
    """Return the XML of BASE_TWB changed by ``steps``, without a parameter of its own."""
    root = book(*steps)
    if without is not None:
        ds = datasource(root, PARAMETERS)
        ds.remove(field(root, without, PARAMETERS))
    return _xml(root)


def _card(param: str) -> Edit:
    """Return an edit that adds a filter card on ``param`` to the window of "Sheet 1"."""
    return in_window_1(
        MARKS_CARD, f"{MARKS_CARD}<card param='{param}' type='filter' />"
    )


def test_field_off_its_sheet_leaves_no_copy_or_instance() -> None:
    root = book(net_off_its_sheet)
    assert _remove(root) == ""
    assert _xml(root) == _expected()


def test_formats_colours_cards_and_highlights_are_removed() -> None:
    root = book(
        net_off_its_sheet,
        in_sales(
            "<style><style-rule element='mark'>"
            f"{colours('[sum:Net:qk]')}{colours('[none:Region:nk]')}"
            "</style-rule></style>"
        ),
        in_sheet_1_style(
            f"<style-rule element='cell'>{number_format(SUM_NET)}"
            f"{number_format(SUM_AMOUNT)}</style-rule>"
            f"<style-rule element='mark'>{colours(SUM_NET)}</style-rule>"
        ),
        _card(SUM_NET),
        window_highlight(f"<field>{NET_KEY}</field><field>{REGION_KEY}</field>"),
    )
    _remove(root)
    assert _xml(root) == _expected(
        in_sales(
            "<style><style-rule element='mark'>"
            f"{colours('[none:Region:nk]')}</style-rule></style>"
        ),
        in_sheet_1_style(
            f"<style-rule element='cell'>{number_format(SUM_AMOUNT)}</style-rule>"
            "<style-rule element='mark' />"
        ),
        window_highlight(f"<field>{REGION_KEY}</field>"),
    )


@pytest.mark.parametrize(
    ("sorts", "left"),
    [
        pytest.param(SPARE_DEFAULT_SORT, (), id="emptied"),
        pytest.param(
            "<default-sorts><computed-sort column='[Spare]' direction='DESC' />"
            f"{REGION_DEFAULT_SORT}</default-sorts>",
            (in_sales(f"<default-sorts>{REGION_DEFAULT_SORT}</default-sorts>"),),
            id="another-field-stays",
        ),
    ],
)
def test_default_sort_is_removed(sorts: str, left: tuple[Edit, ...]) -> None:
    root = book(in_sales(SPARE), in_sales(sorts))
    _remove(root, "[Spare]")
    assert _xml(root) == _expected(*left)


def test_folder_and_hierarchy_entries_go_and_are_named() -> None:
    root = book(in_sales(SPARE), in_sales(geo_and_money("[Spare]")))
    assert _remove(root, "[Spare]") == (
        "Also removed from folder 'Money' and hierarchy 'Geo'."
    )
    assert _xml(root) == _expected(
        in_sales(
            "<drill-paths><drill-path name='Geo'><field>[Region]</field></drill-path>"
            "</drill-paths><folders-common><folder name='Money' /></folders-common>"
        )
    )


def test_parameter_copy_goes_and_parameters_datasource_stays() -> None:
    root = book(sheet_1_parameter_deps(THRESHOLD_COPY))
    assert _remove(root, _THRESHOLD, PARAMETERS) == ""
    assert _xml(root) == _expected(sheet_1_parameter_deps(""), without=_THRESHOLD)
    assert datasource(root, PARAMETERS) is not None


_NAME_BOTH = (
    in_sales(NAME_FIELD),
    in_sales(NAME_SET),
    in_sales(NAME_FOLDER),
    in_sales(NAME_DEFAULT_SORT),
    in_sheet_1_deps(NAME_FIELD + NAME_FIELD_INSTANCE + NAME_SET_INSTANCE),
)


def test_set_beside_a_field_leaves_the_field_entries() -> None:
    root = book(*_NAME_BOTH)
    assert _remove(root, "[Name]", tag="group") == ""
    assert _xml(root) == _expected(
        in_sales(NAME_FIELD),
        in_sales(NAME_FOLDER),
        in_sales(NAME_DEFAULT_SORT),
        in_sheet_1_deps(NAME_FIELD + NAME_FIELD_INSTANCE),
    )


def test_field_beside_a_set_leaves_the_set_instance() -> None:
    root = book(*_NAME_BOTH)
    assert _remove(root, "[Name]", tag="column") == (
        "Also removed from folder 'People'."
    )
    assert _xml(root) == _expected(
        in_sales(NAME_SET),
        in_sales("<folders-common><folder name='People' /></folders-common>"),
        in_sheet_1_deps(NAME_SET_INSTANCE),
    )


def _measure_colours(*keys: str) -> Edit:
    """Return an edit that adds a Measure Names colour entry with one map per key."""
    maps = "".join(
        f"<map to='#4e79a7'><bucket>&quot;[{SALES}].[{key}]&quot;</bucket></map>"
        for key in keys
    )
    return in_sales(
        "<style><style-rule element='mark'><encoding attr='color' "
        f"field='[:Measure Names]' type='palette'>{maps}</encoding>"
        "</style-rule></style>"
    )


_PROFIT_RATIO = calc("Profit Ratio", "[Calculation_1]", "SUM([Amount])")

# Measure Names colours for Amount and for the unused calculated field Profit Ratio
_MEASURE_MAPS = (
    in_sales(_PROFIT_RATIO),
    _measure_colours("sum:Amount:qk", "sum:Calculation_1:qk"),
)


def test_measure_names_map_of_the_field_goes() -> None:
    root = book(*_MEASURE_MAPS)
    assert _remove(root, "[Calculation_1]") == ""
    assert _xml(root) == _expected(_measure_colours("sum:Amount:qk"))


def test_dimension_colour_map_naming_the_field_stays() -> None:
    region_colours = in_sales(
        "<style><style-rule element='mark'><encoding attr='color' "
        "field='[none:Region:nk]' type='palette'><map to='#4e79a7'>"
        f"<bucket>&quot;[{SALES}].[sum:Calculation_1:qk]&quot;</bucket></map>"
        "</encoding></style-rule></style>"
    )
    root = book(in_sales(_PROFIT_RATIO), region_colours)
    _remove(root, "[Calculation_1]")
    assert _xml(root) == _expected(region_colours)


def test_story_point_values_stay() -> None:
    root = book(threshold_in_story)
    _remove(root, _THRESHOLD, PARAMETERS)
    assert _xml(root) == _expected(threshold_in_story, without=_THRESHOLD)


def test_unused_field_with_nothing_else_removes_only_the_element() -> None:
    root = book(in_sales(SPARE))
    assert _remove(root, "[Spare]") == ""
    assert _xml(root) == _expected()


def test_used_field_is_refused_and_the_tree_unchanged() -> None:
    root = book(net_on_rows, in_sales(geo_and_money("[Net]")))
    before = _xml(root)
    with pytest.raises(ToolFailure):
        _remove(root)
    assert _xml(root) == before


# Net in every place that only describes or organises it, with its copy and instances
_EVERY_PLACE = edits(
    net_off_its_sheet,
    in_sales(geo_and_money("[Net]")),
    in_sales(
        f"<style><style-rule element='mark'>{colours('[sum:Net:qk]')}"
        "</style-rule></style>"
    ),
    in_sales(
        "<default-sorts><computed-sort column='[Net]' direction='DESC' "
        "using='[Amount]' /></default-sorts>"
    ),
    in_sheet_1_style(
        "<style-rule element='cell'>"
        + "".join(
            f"<format attr='{attr}' field='{SUM_NET}' value='1' />"
            for attr in (*_FORMATS, "color")
        )
        + f"</style-rule><style-rule element='mark'>{colours(SUM_NET)}</style-rule>"
    ),
    _card(SUM_NET),
    window_highlight(f"<field>{NET_KEY}</field>"),
)

_EVERY_PLACE_USES = {
    ("describes", "datasource", "default sort"),
    ("describes", "datasource", "default colours"),
    ("organised in", "folder", "folder"),
    ("organised in", "hierarchy", "hierarchy"),
    ("describes", "sheet", "colours"),
    *(("describes", "sheet", place) for place in _FORMATS.values()),
    ("describes", "sheet", "format: color"),
}


def _naming(
    root: etree._Element,
    key: tuple[str, str],
    names: dict[str, set[str]],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> list[str]:
    """Return every attribute or text outside story-point values that names ``key``."""
    found: list[str] = []
    for elem in root.iter("*"):
        if any(a.tag in _DELTAS for a in elem.iterancestors()):
            continue
        own = _own_datasource(root, elem)
        for text in (*elem.attrib.values(), elem.text or ""):
            for chain in _chains(str(text), formula=False):
                hit = _resolve_chain(root, chain, own, names, instances)
                if hit is not None and hit[:2] == key:
                    found.append(f"<{elem.tag}> {text}")
    return found


def test_no_reference_is_left_anywhere(
    write_twb: Callable[[str], Path], schema_errors: SchemaErrors
) -> None:
    path = write_twb(_EVERY_PLACE(BASE_TWB))
    root = _parse_workbook(str(path)).getroot()
    assert schema_errors(path) == []
    ds = datasource(root)
    net = field(root, "[Net]")
    uses = {(u.role, u.kind, u.place) for u in _find_uses(root, ds, net)}
    assert uses >= _EVERY_PLACE_USES, uses
    names = _field_names(root)
    instances = _instance_columns(root)
    key = (SALES, "[Net]")
    assert _naming(root, key, names, instances)
    _remove_unused(root, ds, net)
    assert _naming(root, key, names, instances) == []
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    ("steps", "name", "ds_name", "tag"),
    [
        pytest.param(
            (sheet_1_parameter_deps(THRESHOLD_COPY),),
            _THRESHOLD,
            PARAMETERS,
            None,
            id="emptied-dependencies",
        ),
        pytest.param(_NAME_BOTH, "[Name]", SALES, "group", id="set-beside-field"),
        pytest.param(_NAME_BOTH, "[Name]", SALES, "column", id="field-beside-set"),
        pytest.param(
            _MEASURE_MAPS, "[Calculation_1]", SALES, None, id="measure-names-map"
        ),
    ],
)
def test_cleaned_workbook_is_schema_valid(
    write_twb: Callable[[str], Path],
    schema_errors: SchemaErrors,
    steps: tuple[Edit, ...],
    name: str,
    ds_name: str,
    tag: str | None,
) -> None:
    path = write_twb(edits(*steps)(BASE_TWB))
    root = _parse_workbook(str(path)).getroot()
    assert schema_errors(path) == []
    _remove(root, name, ds_name, tag)
    assert schema_errors(path) == []
