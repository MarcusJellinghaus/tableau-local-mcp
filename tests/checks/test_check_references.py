"""The reference checks of pages, datasource filters, filter and set levels and actions."""

from html import escape
from urllib.parse import quote

import pytest
from check_samples import DS, Damage

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.report import line
from tableau_local_mcp.checks.run import check_file

PRODUCT = f"[{DS}].[none:Product:nk]"
GONE = f"[{DS}].[none:Gone:nk]"
COLS = "<cols />"
OBJECT_GRAPH = "<object-graph>"
EXTRACT = "<extract count"
FILTER_COMMAND = "<command command='tsc:tsl-filter'>"
BRUSH_COMMAND = "<command command='tsc:brush'>"
NAVIGATE_COMMAND = "<command command='tsc:tsl-navigate'>"
FILTER_LEVEL = "level='[none:Product:nk]'"


def _pages(ref: str) -> tuple[str, str]:
    return (COLS, f"{COLS}<pages>{ref}</pages>")


def _datasource_filter(column: str, level: str) -> tuple[str, str]:
    return (
        OBJECT_GRAPH,
        f"<filter class='categorical' column='{column}'>"
        f"<groupfilter function='level-members' level='{level}' /></filter>"
        f"{OBJECT_GRAPH}",
    )


def _set(level: str) -> tuple[str, str]:
    return (
        EXTRACT,
        "<group caption='Top' name='[Set 1]' name-style='unqualified'>"
        f"<groupfilter function='member' level='{level}' member='&quot;East&quot;' />"
        f"</group>{EXTRACT}",
    )


def _link(command: str, expression: str) -> tuple[str, str]:
    """Put a link with the expression before the command of an action."""
    link = (
        f"<link caption='Link' delimiter=',' escape='\\' expression='{escape(expression)}'"
        " include-null='true' multi-select='true' url-escape='true' />"
    )
    return (command, f"{link}{command}")


def _mapping(dashboard: str, target: str, source: str) -> str:
    """Return a filter's tsl: link as Tableau writes it, names percent-encoded."""
    return f"tsl:{quote(dashboard, safe='')}?{quote(target, safe='')}~s0=<{source}~na>"


def _param(command: str, name: str, value: str) -> tuple[str, str]:
    return (command, f"{command}<param name='{name}' value='{escape(value)}' />")


def _has(found: list[Finding], kind: str, part: str) -> bool:
    """Tell whether a finding of this kind holds part in its owner and message."""
    return any(f.kind == kind and part in f.text for f in found)


@pytest.mark.parametrize(
    ("replacements", "kind", "part"),
    [
        (
            # As text: what the schema refuses must still be checked
            [_pages(GONE)],
            "pages",
            "worksheet 'Sheet 1': [none:Gone:nk] is used but not declared",
        ),
        (
            [_pages(f"<column>{GONE}</column>")],
            "pages",
            "worksheet 'Sheet 1': [none:Gone:nk] is used but not declared",
        ),
        (
            [_datasource_filter("[Gone]", "[Region]")],
            "datasource-filter",
            "datasource 'demo': [Gone] is used but not declared",
        ),
        (
            [_datasource_filter("[Region]", "[Gone]")],
            "datasource-filter",
            "datasource 'demo': [Gone] is used but not declared",
        ),
        ([_set("[Gone]")], "set", "field 'Top': [Gone] is used but not declared"),
    ],
)
def test_damage_is_found(
    damage: Damage, replacements: list[tuple[str, str]], kind: str, part: str
) -> None:
    found = check_file(damage(*replacements))
    assert _has(found, kind, part), found


@pytest.mark.parametrize(
    ("replacements", "kind", "part"),
    [
        (
            [(FILTER_LEVEL, "level='[none:Gone:nk]'")],
            "filter",
            "worksheet 'Sheet 1': [none:Gone:nk] is used but not declared",
        ),
        (
            [_link(FILTER_COMMAND, _mapping("Dash", GONE, PRODUCT))],
            "action",
            "action 'Filter': [none:Gone:nk] is used but not declared",
        ),
        (
            [_link(FILTER_COMMAND, _mapping("Dash", PRODUCT, GONE))],
            "action",
            "action 'Filter': [none:Gone:nk] is used but not declared",
        ),
        (
            [_link(NAVIGATE_COMMAND, f"https://example.com/?p=<{GONE}>")],
            "action",
            "action 'Web': [none:Gone:nk] is used but not declared",
        ),
        (
            [_param(BRUSH_COMMAND, "source-field", GONE)],
            "action",
            "action 'All': [none:Gone:nk] is used but not declared",
        ),
        (
            [_link(FILTER_COMMAND, _mapping("Gone", PRODUCT, PRODUCT))],
            "action",
            "action 'Filter': unknown sheet or dashboard 'Gone'",
        ),
        (
            [_link(FILTER_COMMAND, _mapping("Gone Away", PRODUCT, PRODUCT))],
            "action",
            "action 'Filter': unknown sheet or dashboard 'Gone Away'",
        ),
    ],
)
def test_dashboard_damage_is_found(
    damage_rich: Damage, replacements: list[tuple[str, str]], kind: str, part: str
) -> None:
    found = check_file(damage_rich(*replacements))
    assert _has(found, kind, part), found


def test_datasource_action_is_checked(damage: Damage) -> None:
    action = (
        "<actions><action caption='Ds' name='[Action9_A]'>"
        f"<link caption='L' expression='{escape(_mapping('Gone', GONE, PRODUCT))}' />"
        "</action></actions>"
    )
    found = check_file(damage((EXTRACT, f"{action}{EXTRACT}")))
    kind = "datasource-action"
    assert _has(found, kind, "action 'Ds': unknown sheet or dashboard 'Gone'")
    assert _has(found, kind, "action 'Ds': [none:Gone:nk] is used but")
    # remove_action leaves the actions of a datasource alone.
    lines = [line(f) for f in found if f.owner == "action 'Ds'"]
    assert len(lines) == 2
    assert not any("remove_action" in text for text in lines), lines


@pytest.mark.parametrize("target", ["Sheet 1", "Dash", "Gone"])
def test_sheet_of_a_go_to_sheet_action_is_checked(
    damage_rich: Damage, target: str
) -> None:
    action = (
        "<nav-action caption='Go' name='[Action9_A]'>"
        "<source dashboard='Dash' type='sheet' />"
        f"<params><param name='sheet' value='{target}' /></params>"
        "</nav-action></actions>"
    )
    found = check_file(damage_rich(("</actions>", action)))
    part = "action 'Go': unknown sheet or dashboard 'Gone'"
    assert _has(found, "action", part) == (target == "Gone"), found
    if target != "Gone":
        assert found == []


@pytest.mark.parametrize(
    "replacements",
    [
        [_datasource_filter("[Region]", "[Region]")],
        [_set("[Region]")],
        [_pages(f"<column>{PRODUCT}</column>")],
    ],
)
def test_valid_references_are_clean(
    damage: Damage, replacements: list[tuple[str, str]]
) -> None:
    assert check_file(damage(*replacements)) == []


@pytest.mark.parametrize(
    "replacements",
    [
        [_link(FILTER_COMMAND, _mapping("Dash", PRODUCT, PRODUCT))],
        [_link(NAVIGATE_COMMAND, "https://example.com/?p=<Product>&q=<Gone>")],
        [_link(NAVIGATE_COMMAND, f"https://example.com/?p=<{PRODUCT}>")],
        [_param(BRUSH_COMMAND, "field-captions", "Gone,[x].[y],anything")],
        [_param(BRUSH_COMMAND, "source-field", PRODUCT)],
    ],
)
def test_valid_actions_are_clean(
    damage_rich: Damage, replacements: list[tuple[str, str]]
) -> None:
    assert check_file(damage_rich(*replacements)) == []
