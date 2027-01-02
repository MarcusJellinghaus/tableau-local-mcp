"""add_mark_property on Tooltip: a dimension is written aggregated, as Tableau draws it.

Tableau draws nothing for a dimension on Tooltip as ``[none:X:nk]``; the tool writes
``attr:`` (derivation ``Attribute``), ``min:`` / ``max:`` when asked, ``usr:`` for an
aggregated calculated dimension. Other shelves and measures keep the reference they
had. The aggregated reference replaces the field's
``none:`` on Tooltip and in the custom tooltip text, unless that ``none:`` is on another
shelf.
"""

from collections.abc import Callable
from pathlib import Path
from xml.sax.saxutils import escape

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    add_mark_property,
)
from tableau_local_mcp.tools.tooltips import ModifyTooltipInput, modify_tooltip
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]

_ATTR_NOTE = "Written as ATTR(Region): shows * for several values."

_ORDER_DATE_COLUMN = (
    "<column caption='Order Date' datatype='date' name='[Order Date]' "
    "role='dimension' type='ordinal' />"
)

# An aggregated calculated dimension of Sales
_CALC_DIMENSION = (
    "\n      <column caption='Band' datatype='string' name='[Calculation_9]' "
    "role='dimension' type='nominal'>\n"
    "        <calculation class='tableau' "
    'formula=\'IF SUM([Amount]) &gt; 0 THEN "a" ELSE "b" END\' />\n'
    "      </column>"
)

_WITH_CALC_DIMENSION = BASE_TWB.replace(
    _ORDER_DATE_COLUMN, _ORDER_DATE_COLUMN + _CALC_DIMENSION, 1
)


def _aggregation_off(value: str, base: str = BASE_TWB) -> str:
    """Return base whose Sheet 2 has aggregation switched off."""
    head, sep, rest = base.partition("<worksheet name='Sheet 2'>")
    old = "<aggregation value='true' />"
    assert rest.count(old) == 1
    return head + sep + rest.replace(old, f"<aggregation value='{value}' />")


def _sheet(path: Path, name: str = "Sheet 2") -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return next(w for w in root.iter("worksheet") if w.get("name") == name)


def _sheet_2(path: Path) -> etree._Element:
    return _sheet(path)


def _add(
    run_tool: RunTool,
    path: Path,
    field_name: str,
    mark_property: str = "tooltip",
    aggregation: str | None = None,
    sheet: str = "Sheet 2",
) -> str:
    return run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name=sheet,
        mark_property=mark_property,
        field_name=field_name,
        aggregation=aggregation,
    )


def _columns(path: Path, tag: str, sheet: str = "Sheet 2") -> list[str | None]:
    return [e.get("column") for e in _sheet(path, sheet).iter(tag)]


def _instance(path: Path, name: str) -> etree._Element:
    found = [
        ci for ci in _sheet_2(path).iter("column-instance") if ci.get("name") == name
    ]
    assert len(found) == 1, name
    return found[0]


def test_region_on_tooltip_is_written_as_attr(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "Region")

    assert reply == f"Added tooltip attr:Region:nk on 'Sheet 2'. {_ATTR_NOTE}"
    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Region:nk]"]
    ci = _instance(path, "[attr:Region:nk]")
    assert ci.get("column") == "[Region]"
    assert ci.get("derivation") == "Attribute"
    assert ci.get("type") == "nominal"


def test_ordinal_dimension_keeps_its_suffix_and_type(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _add(run_tool, path, "Order Date")

    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Order Date:ok]"]
    ci = _instance(path, "[attr:Order Date:ok]")
    assert ci.get("derivation") == "Attribute"
    assert ci.get("type") == "ordinal"


def test_typed_none_becomes_attr(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "none:Region:nk")

    assert reply == f"Added tooltip attr:Region:nk on 'Sheet 2'. {_ATTR_NOTE}"
    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Region:nk]"]


@pytest.mark.parametrize(
    ("aggregation", "derivation"), [("min", "Min"), ("max", "Max")]
)
def test_min_and_max_apply_to_a_dimension(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    aggregation: str,
    derivation: str,
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "Region", aggregation=aggregation)

    name = f"{aggregation}:Region:nk"
    assert reply == f"Added tooltip {name} on 'Sheet 2'."
    assert _columns(path, "tooltip") == [f"[federated.sales].[{name}]"]
    ci = _instance(path, f"[{name}]")
    assert ci.get("derivation") == derivation
    assert ci.get("type") == "nominal"


def test_other_aggregation_on_a_dimension_is_replaced_by_attr(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "Region", aggregation="sum")

    assert reply == (
        f"Added tooltip attr:Region:nk on 'Sheet 2'. {_ATTR_NOTE} "
        "Aggregation 'sum' doesn't apply to a dimension on Tooltip; only min and max do."
    )
    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Region:nk]"]


def test_aggregated_calculated_dimension_gets_usr(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_WITH_CALC_DIMENSION)

    reply = _add(run_tool, path, "Band", aggregation="min")

    assert reply == "Added tooltip usr:Calculation_9:nk on 'Sheet 2'."
    assert _columns(path, "tooltip") == ["[federated.sales].[usr:Calculation_9:nk]"]
    ci = _instance(path, "[usr:Calculation_9:nk]")
    assert ci.get("derivation") == "User"
    assert ci.get("type") == "nominal"


@pytest.mark.parametrize(
    ("base", "field_name", "name", "note"),
    [
        (BASE_TWB, "Region", "attr:Region:nk", f" {_ATTR_NOTE}"),
        (
            BASE_TWB,
            "Order Date",
            "attr:Order Date:ok",
            " Written as ATTR(Order Date): shows * for several values.",
        ),
        (_WITH_CALC_DIMENSION, "Band", "usr:Calculation_9:nk", ""),
    ],
    ids=["text", "date", "aggregated_calculation"],
)
@pytest.mark.parametrize("value", ["false", "0"])
def test_aggregation_off_writes_aggregated(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    value: str,
    base: str,
    field_name: str,
    name: str,
    note: str,
) -> None:
    path = write_twb(_aggregation_off(value, base=base))

    reply = _add(run_tool, path, field_name)

    assert reply == f"Added tooltip {name} on 'Sheet 2'.{note}"
    assert _columns(path, "tooltip") == [f"[federated.sales].[{name}]"]


@pytest.mark.parametrize(
    "twb",
    [BASE_TWB, _aggregation_off("false")],
    ids=["aggregated", "aggregation_off"],
)
def test_typed_attr_is_written_as_typed(
    write_twb: Callable[[str], Path], run_tool: RunTool, twb: str
) -> None:
    path = write_twb(twb)

    reply = _add(run_tool, path, "attr:Region:nk")

    assert reply == f"Added tooltip attr:Region:nk on 'Sheet 2'. {_ATTR_NOTE}"
    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Region:nk]"]
    assert _instance(path, "[attr:Region:nk]").get("derivation") == "Attribute"


def test_typed_attr_off_tooltip_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure) as caught:
        _add(run_tool, path, "attr:Region:nk", mark_property="color")

    assert str(caught.value).startswith(
        "Field 'attr:Region:nk' has the unknown prefix 'attr'. Use: none, sum,"
    )


@pytest.mark.parametrize(
    ("mark_property", "tag"), [("color", "color"), ("detail", "lod")]
)
def test_other_shelves_keep_none(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    mark_property: str,
    tag: str,
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "Region", mark_property=mark_property)

    note = (
        " The color legend is hidden; modify_legend shows it."
        if mark_property == "color"
        else ""
    )
    assert reply == f"Added {mark_property} none:Region:nk on 'Sheet 2'.{note}"
    assert _columns(path, tag) == ["[federated.sales].[none:Region:nk]"]


@pytest.mark.parametrize(
    ("field_name", "instance", "derivation"),
    [
        ("Amount", "[sum:Amount:qk]", "Sum"),
        ("Profit Ratio", "[usr:Calculation_1:qk]", "User"),
    ],
    ids=["measure", "calculated_measure"],
)
def test_measures_on_tooltip_are_unchanged(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    field_name: str,
    instance: str,
    derivation: str,
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, field_name)

    assert reply == f"Added tooltip {instance[1:-1]} on 'Sheet 2'."
    assert _columns(path, "tooltip") == [f"[federated.sales].{instance}"]
    assert _instance(path, instance).get("derivation") == derivation


_NONE_REGION = "[federated.sales].[none:Region:nk]"
_ATTR_REGION = "[federated.sales].[attr:Region:nk]"
_REPLACED_REGION = "Replaced tooltip none:Region:nk with attr:Region:nk"

# The one pane of Sheet 2 in BASE_TWB
_SHEET_2_PANE = """          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
            <encodings />
          </pane>
"""

_SHEET_1_ENCODINGS_END = "            </encodings>\n          </pane>"


def _custom(texts: tuple[str, ...]) -> str:
    """Return a <customized-tooltip> holding one run per text."""
    if not texts:
        return ""
    runs = "".join(f"<run>{escape(t)}</run>" for t in texts)
    return f"<customized-tooltip><formatted-text>{runs}</formatted-text></customized-tooltip>"


def _pane(
    tooltips: tuple[str, ...] = (), texts: tuple[str, ...] = (), other: str = ""
) -> str:
    """Return a pane with these Tooltip fields, other encodings and custom text runs."""
    encs = "".join(f"<tooltip column='{c}' />" for c in tooltips) + other
    return (
        "<pane><view><breakdown value='auto' /></view><mark class='Automatic' />"
        f"<encodings>{encs}</encodings>{_custom(texts)}</pane>"
    )


def _with_panes(*panes: str, base: str = BASE_TWB) -> str:
    """Return base whose Sheet 2 has these panes instead of its one empty pane."""
    assert base.count(_SHEET_2_PANE) == 1
    return base.replace(_SHEET_2_PANE, "".join(panes))


def _runs(path: Path, sheet: str = "Sheet 2") -> list[str | None]:
    return [r.text for r in _sheet(path, sheet).iter("run")]


def _pane_tooltips(path: Path) -> list[list[str | None]]:
    return [
        [e.get("column") for e in pane.iterfind("encodings/tooltip")]
        for pane in _sheet_2(path).iter("pane")
    ]


def test_none_on_tooltip_is_replaced(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_panes(_pane((_NONE_REGION,))))

    reply = _add(run_tool, path, "Region")

    assert reply == f"{_REPLACED_REGION} on 'Sheet 2'. {_ATTR_NOTE}"
    assert _columns(path, "tooltip") == [_ATTR_REGION]


def test_none_is_removed_from_every_pane(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_panes(_pane((_NONE_REGION,)), _pane((_NONE_REGION,))))

    _add(run_tool, path, "Region")

    assert _pane_tooltips(path) == [[_ATTR_REGION], []]


def test_none_is_removed_in_every_suffix(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    olds = (
        "[federated.sales].[none:Order Date:ok]",
        "[federated.sales].[none:Order Date:qk]",
    )
    path = write_twb(_with_panes(_pane(olds)))

    reply = _add(run_tool, path, "Order Date")

    assert reply.startswith(
        "Replaced tooltip none:Order Date:ok, none:Order Date:qk "
        "with attr:Order Date:ok on 'Sheet 2'."
    )
    assert _columns(path, "tooltip") == ["[federated.sales].[attr:Order Date:ok]"]


def test_leftover_none_beside_attr_is_removed(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_panes(_pane((_ATTR_REGION, _NONE_REGION))))

    reply = _add(run_tool, path, "Region")

    assert reply.startswith(f"{_REPLACED_REGION} on 'Sheet 2'.")
    assert _columns(path, "tooltip") == [_ATTR_REGION]


def test_attr_already_there_is_no_change(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_with_panes(_pane((_ATTR_REGION,))))

    reply = _add(run_tool, path, "Region")

    assert reply == "No change: 'Region' is already on the tooltip shelf of 'Sheet 2'."
    assert _columns(path, "tooltip") == [_ATTR_REGION]


@pytest.mark.parametrize(
    "tooltips", [(), (_ATTR_REGION,)], ids=["not_on_tooltip", "attr_on_tooltip"]
)
def test_placeholder_becomes_attr(
    write_twb: Callable[[str], Path], run_tool: RunTool, tooltips: tuple[str, ...]
) -> None:
    path = write_twb(_with_panes(_pane(tooltips, ("Region: ", f"<{_NONE_REGION}>"))))

    reply = _add(run_tool, path, "Region")

    assert reply.startswith(f"{_REPLACED_REGION} on 'Sheet 2'.")
    assert _runs(path) == ["Region: ", f"<{_ATTR_REGION}>"]
    assert _columns(path, "tooltip") == [_ATTR_REGION]


def test_placeholder_of_a_field_on_rows_is_kept(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    sheet_1, sep, rest = BASE_TWB.partition("<worksheet name='Sheet 2'>")
    assert sheet_1.count(_SHEET_1_ENCODINGS_END) == 1
    sheet_1 = sheet_1.replace(
        _SHEET_1_ENCODINGS_END,
        f"<tooltip column='{_NONE_REGION}' /></encodings>"
        f"{_custom((f'<{_NONE_REGION}>',))}</pane>",
    )
    path = write_twb(sheet_1 + sep + rest)

    reply = _add(run_tool, path, "Region", sheet="Sheet 1")

    assert reply.startswith(f"{_REPLACED_REGION} on 'Sheet 1'.")
    assert _runs(path, "Sheet 1") == [f"<{_NONE_REGION}>"]
    assert _columns(path, "tooltip", "Sheet 1") == [_ATTR_REGION]


def test_color_counts_as_another_shelf(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    color = f"<color column='{_NONE_REGION}' />"
    path = write_twb(_with_panes(_pane((), (f"<{_NONE_REGION}>",), other=color)))

    reply = _add(run_tool, path, "Region")

    assert reply.startswith("Added tooltip attr:Region:nk on 'Sheet 2'.")
    assert _runs(path) == [f"<{_NONE_REGION}>"]


def test_filter_does_not_count_as_another_shelf(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    twb = _with_panes(_pane((), (f"<{_NONE_REGION}>",)))
    head, sep, rest = twb.partition("<worksheet name='Sheet 2'>")
    old = "<aggregation value='true' />"
    assert rest.count(old) == 1
    region_filter = (
        f"<filter class='categorical' column='{_NONE_REGION}'>"
        "<groupfilter function='level-members' level='[none:Region:nk]' /></filter>"
    )
    path = write_twb(head + sep + rest.replace(old, region_filter + old))

    _add(run_tool, path, "Region")

    assert _runs(path) == [f"<{_ATTR_REGION}>"]


def test_sheet_run_is_unchanged(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    sheet_run = f'<Sheet name="X" filter="<{_NONE_REGION}>">'
    path = write_twb(_with_panes(_pane((), (sheet_run, f"<{_NONE_REGION}>"))))

    _add(run_tool, path, "Region")

    assert _runs(path) == [sheet_run, f"<{_ATTR_REGION}>"]


def test_tooltip_text_set_first_is_repaired(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        modify_tooltip,
        ModifyTooltipInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        tooltip_lines=[{"segments": [{"text": "<Region>"}]}],
    )
    assert _runs(path) == [f"<{_NONE_REGION}>"]

    _add(run_tool, path, "Region")

    assert _runs(path) == [f"<{_ATTR_REGION}>"]


def test_min_replaces_none(write_twb: Callable[[str], Path], run_tool: RunTool) -> None:
    path = write_twb(_with_panes(_pane((_NONE_REGION,), (f"<{_NONE_REGION}>",))))

    reply = _add(run_tool, path, "Region", aggregation="min")

    min_region = "[federated.sales].[min:Region:nk]"
    assert reply == "Replaced tooltip none:Region:nk with min:Region:nk on 'Sheet 2'."
    assert _columns(path, "tooltip") == [min_region]
    assert _runs(path) == [f"<{min_region}>"]


def test_aggregation_off_replaces_none(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(
        _with_panes(_pane((), (f"<{_NONE_REGION}>",)), base=_aggregation_off("false"))
    )

    reply = _add(run_tool, path, "Region")

    assert reply == f"{_REPLACED_REGION} on 'Sheet 2'. {_ATTR_NOTE}"
    assert _columns(path, "tooltip") == [_ATTR_REGION]
    assert _runs(path) == [f"<{_ATTR_REGION}>"]
