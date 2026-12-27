"""Tests for the readers of a worksheet's filters and tooltip."""

import pytest
from lxml import etree

from tableau_local_mcp.describe.sheets import (
    _annotations,
    _compute_using,
    _FilterValues,
    _read_filter,
    _read_tooltip,
    _sheet_settings,
    _Tooltip,
)

_COL = "[federated.a].[none:Region:nk]"
_AMOUNT = "[federated.a].[sum:Amount:qk]"
_PROFIT = "[federated.a].[sum:Profit:qk]"


def _filter(xml: str) -> _FilterValues:
    return _read_filter(etree.fromstring(xml))


def test_member_filter_includes_its_member() -> None:
    values = _filter(
        f"<filter class='categorical' column='{_COL}'>"
        "<groupfilter function='member' level='[none:Region:nk]' member='&quot;East&quot;' />"
        "</filter>"
    )

    assert values == _FilterValues("categorical", ['"East"'], [], [])


def test_union_filter_includes_every_member_in_order() -> None:
    values = _filter(
        f"<filter class='categorical' column='{_COL}'>"
        "<groupfilter function='union'>"
        "<groupfilter function='member' member='&quot;West&quot;' />"
        "<groupfilter function='member' member='&quot;East&quot;' />"
        "</groupfilter></filter>"
    )

    assert values == _FilterValues("categorical", ['"West"', '"East"'], [], [])


def test_except_filter_excludes_its_members() -> None:
    values = _filter(
        f"<filter class='categorical' column='{_COL}'>"
        "<groupfilter function='except'>"
        "<groupfilter function='level-members' level='[none:Region:nk]' />"
        "<groupfilter function='union'>"
        "<groupfilter function='member' member='&quot;North&quot;' />"
        "<groupfilter function='member' member='&quot;South&quot;' />"
        "</groupfilter></groupfilter></filter>"
    )

    assert values == _FilterValues("categorical", [], ['"North"', '"South"'], [])


def test_range_filter_keeps_its_bounds_and_nulls() -> None:
    values = _filter(
        "<filter class='quantitative' column='[federated.a].[sum:Amount:qk]' "
        "include-null='false'><min>10</min><max>200</max></filter>"
    )

    assert values == _FilterValues(
        "quantitative", [], [], ["range 10 to 200", "include nulls false"]
    )


@pytest.mark.parametrize("attribute", ["period-type-v2", "period-type"])
def test_relative_date_filter_keeps_its_periods(attribute: str) -> None:
    values = _filter(
        "<filter class='relative-date' column='[federated.a].[none:Order Date:qk]' "
        "first-period='-2' include-future='true' last-period='0' "
        f"{attribute}='month' />"
    )

    assert values == _FilterValues(
        "relative-date",
        [],
        [],
        ["relative date month, periods -2 to 0, include future true"],
    )


def _tooltip(body: str) -> _Tooltip:
    return _read_tooltip(etree.fromstring(f"<worksheet name='S'>{body}</worksheet>"))


def test_custom_tooltip_has_its_text_and_viz_sheets() -> None:
    tip = _tooltip(
        "<table><panes><pane><customized-tooltip><formatted-text>"
        "<run bold='true'>Sales: </run><run>&lt;[federated.a].[sum:Amount:qk]&gt;</run>"
        "<run vizref='Detail'>&lt;Sheet name=&quot;Detail&quot;&gt;</run>"
        "</formatted-text></customized-tooltip></pane></panes></table>"
    )

    assert tip.kind == "custom"
    assert tip.text == ('Sales: <[federated.a].[sum:Amount:qk]><Sheet name="Detail">')
    assert tip.viz == ["Detail"]


def test_empty_custom_tooltip_is_custom() -> None:
    tip = _tooltip("<table><panes><pane><customized-tooltip /></pane></panes></table>")

    assert tip == _Tooltip("custom", "", [])


def test_sheet_with_a_table_and_no_tooltip_has_the_default() -> None:
    assert _tooltip("<table />") == _Tooltip("default", "", [])


def test_sheet_without_a_table_has_no_view() -> None:
    assert _tooltip("") == _Tooltip("no view", "", [])


def _annotation(kind: str, runs: str, rest: str = "") -> str:
    return (
        f"<annotation class='{kind}' id='3'><formatted-text>{runs}</formatted-text>"
        f"{rest}</annotation>"
    )


def test_annotations_have_type_and_run_text_in_file_order() -> None:
    ws = etree.fromstring(
        "<worksheet name='S'><table><annotations>"
        + _annotation("point", "<run>Return wave</run>", "<body x='-37' y='12' />")
        + _annotation(
            "area",
            "<run hyperlink='https://x.example/'>Peak</run><run>Æ\nin March</run>",
        )
        + _annotation("mark", "")
        + "</annotations></table></worksheet>"
    )

    assert _annotations(ws) == [
        ("point", "Return wave"),
        ("area", "Peak in March"),
        ("mark", ""),
    ]


def test_annotations_outside_the_table_are_not_read() -> None:
    ws = etree.fromstring(
        "<worksheet name='S'><annotations>"
        + _annotation("area", "<run>Story note</run>")
        + "</annotations><table /></worksheet>"
    )

    assert not _annotations(ws)


def test_compute_using_reads_the_ordering_field() -> None:
    calc = etree.fromstring(
        "<table-calc ordering-type='Field' ordering-field='[federated.a].[Region]' />"
    )

    assert _compute_using(calc) == ["[federated.a].[Region]"]


def test_compute_using_reads_each_order_child_in_file_order() -> None:
    calc = etree.fromstring(
        "<table-calc ordering-type='Field'>"
        "<order field='[federated.a].[Region]' /><order field='[federated.a].[Category]' />"
        "</table-calc>"
    )

    assert _compute_using(calc) == [
        "[federated.a].[Region]",
        "[federated.a].[Category]",
    ]


def test_compute_using_names_an_ordering_type_without_fields() -> None:
    assert _compute_using(etree.fromstring("<table-calc ordering-type='Rows' />")) == [
        "Rows"
    ]


@pytest.mark.parametrize(
    "xml", [None, "<table-calc />", "<table-calc ordering-type='Field' />"]
)
def test_compute_using_is_empty_without_a_direction(xml: str | None) -> None:
    calc = None if xml is None else etree.fromstring(xml)

    assert _compute_using(calc) == []


def _settings(rules: str) -> list[tuple[str, str]]:
    ws = etree.fromstring(
        f"<worksheet name='S'><table><style>{rules}</style></table></worksheet>"
    )
    return _sheet_settings(etree.Element("workbook"), ws, lambda chain: f"<{chain}>")


def _space(field: str, rest: str) -> str:
    return (
        f"<encoding attr='space' class='0' field='{field}'"
        f" field-type='quantitative' scope='rows' type='space' {rest} />"
    )


def test_sheet_settings_name_axis_titles_and_ranges_per_field() -> None:
    settings = _settings(
        "<style-rule element='axis'>"
        f"<format attr='title' class='0' field='{_AMOUNT}' scope='rows'"
        " value='Revenue' />"
        "<format attr='title' value='' />"
        + _space(_AMOUNT, "min='0.0' max='1000.0' range-type='fixed'")
        + _space(_PROFIT, "min='5.0' range-type='fixedmin'")
        + "</style-rule>"
    )

    assert settings == [
        (f"axis <{_AMOUNT}>", 'title "Revenue", range 0.0 to 1000.0'),
        ("axes", "title hidden"),
        (f"axis <{_PROFIT}>", "from 5.0"),
    ]


def test_sheet_settings_name_an_upper_bound_alone() -> None:
    settings = _settings(
        "<style-rule element='axis'>"
        + _space(_AMOUNT, "max='80.0' range-type='fixedmax'")
        + "</style-rule>"
    )

    assert settings == [(f"axis <{_AMOUNT}>", "up to 80.0")]


def test_sheet_settings_leave_out_a_dual_axis_without_range() -> None:
    settings = _settings(
        "<style-rule element='axis'>"
        + _space(_AMOUNT, "fold='true' synchronized='true'")
        + "<format attr='display' value='false' /></style-rule>"
        "<style-rule element='cell'><format attr='title' value='x' /></style-rule>"
    )

    assert not settings


def test_sheet_settings_of_a_sheet_without_a_table_are_empty() -> None:
    ws = etree.fromstring("<worksheet name='S' />")

    assert not _sheet_settings(etree.Element("workbook"), ws, str)


def _legend_settings(cards: str | None) -> list[tuple[str, str]]:
    """Read the settings of sheet S, encoded by colour and size, with these cards."""
    window = (
        "" if cards is None else f"<window class='worksheet' name='S'>{cards}</window>"
    )
    root = etree.fromstring(
        "<workbook><worksheets><worksheet name='S'><table><panes><pane><encodings>"
        f"<color column='{_COL}' /><size column='{_AMOUNT}' />"
        f"<color column='{_COL}' />"
        "</encodings></pane></panes></table></worksheet></worksheets>"
        # A dashboard window of the same name holds no legend of the sheet
        "<windows><window class='dashboard' name='S'><cards><edge name='right'>"
        f"<strip size='160'><card param='{_AMOUNT}' type='size' /></strip>"
        f"</edge></cards></window>{window}</windows></workbook>"
    )
    ws = root.find("worksheets/worksheet")
    assert ws is not None
    return _sheet_settings(root, ws, lambda chain: f"<{chain}>")


def test_legend_with_a_card_is_shown_and_without_one_hidden() -> None:
    settings = _legend_settings(
        "<cards><edge name='right'><strip size='160'>"
        f"<card pane-specification-id='0' param='{_COL}' type='color' />"
        "</strip></edge></cards>"
    )

    assert settings == [
        ("legends", f"color <{_COL}> shown, size <{_AMOUNT}> hidden"),
    ]


@pytest.mark.parametrize("cards", [None, "", "<cards />"])
def test_legends_of_a_sheet_without_window_cards_are_hidden(cards: str | None) -> None:
    settings = _legend_settings(cards)

    assert settings == [
        ("legends", f"color <{_COL}> hidden, size <{_AMOUNT}> hidden"),
    ]


def test_sheet_without_a_legend_encoding_has_no_legends() -> None:
    root = etree.fromstring(
        "<workbook><worksheets><worksheet name='S'><table><panes><pane><encodings>"
        f"<text column='{_AMOUNT}' />"
        "</encodings></pane></panes></table></worksheet></worksheets>"
        "<windows><window class='worksheet' name='S'><cards /></window></windows>"
        "</workbook>"
    )
    ws = root.find("worksheets/worksheet")
    assert ws is not None

    assert not _sheet_settings(root, ws, str)


def _calc_settings(*columns: str) -> list[tuple[str, str]]:
    """Read the settings of sheet S whose view holds these column copies."""
    ws = etree.fromstring(
        "<worksheet name='S'><table><view>"
        f"<datasource-dependencies datasource='federated.a'>{''.join(columns)}"
        "</datasource-dependencies></view></table></worksheet>"
    )
    return _sheet_settings(etree.Element("workbook"), ws, lambda chain: f"<{chain}>")


def _calc(name: str, table_calc: str) -> str:
    return (
        f"<column name='[{name}]' role='measure'>"
        f"<calculation class='tableau' formula='RUNNING_SUM(SUM([Amount]))'>"
        f"{table_calc}</calculation></column>"
    )


def test_sheet_settings_name_the_compute_using_of_each_table_calculation() -> None:
    settings = _calc_settings(
        _calc("C1", f"<table-calc ordering-field='{_COL}' ordering-type='Field' />"),
        _calc(
            "C2",
            "<table-calc ordering-type='Field'>"
            f"<order field='{_COL}' /><order field='{_AMOUNT}' /></table-calc>",
        ),
        _calc("C3", "<table-calc ordering-type='Rows' />"),
        _calc("C4", ""),
        "<column name='[Region]' role='dimension' />",
    )

    assert settings == [
        ("compute using <[federated.a].[C1]>", f"<{_COL}>"),
        ("compute using <[federated.a].[C2]>", f"<{_COL}>, <{_AMOUNT}>"),
        ("compute using <[federated.a].[C3]>", "<Rows>"),
    ]


def _instance(column: str, table_calc: str) -> str:
    return (
        f"<column-instance column='[{column}]' derivation='User'"
        f" name='[usr:{column}:qk]' pivot='key' type='quantitative'>"
        f"{table_calc}</column-instance>"
    )


def test_the_instance_compute_using_wins_over_the_field_default() -> None:
    settings = _calc_settings(
        _calc("C1", f"<table-calc ordering-field='{_COL}' ordering-type='Field' />"),
        _calc("C2", ""),
        _instance("C1", "<table-calc ordering-type='Columns' />"),
        _instance(
            "C2", f"<table-calc ordering-field='{_AMOUNT}' ordering-type='Field' />"
        ),
    )

    assert settings == [
        ("compute using <[federated.a].[C1]>", "<Columns>"),
        ("compute using <[federated.a].[C2]>", f"<{_AMOUNT}>"),
    ]


def test_an_instance_without_a_direction_keeps_the_field_default() -> None:
    settings = _calc_settings(
        _calc("C1", f"<table-calc ordering-field='{_COL}' ordering-type='Field' />"),
        _instance("C1", ""),
    )

    assert settings == [("compute using <[federated.a].[C1]>", f"<{_COL}>")]


def test_a_quick_table_calculation_on_a_plain_field_is_not_read() -> None:
    settings = _calc_settings(
        "<column name='[Amount]' role='measure' />",
        "<column-instance column='[Amount]' derivation='Sum' name='[pcto:sum:Amount:qk]'"
        " pivot='key' type='quantitative'><table-calc ordering-type='Rows' />"
        "</column-instance>",
    )

    assert not settings
