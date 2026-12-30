"""_worksheet_named: exact name first, then ignoring case; a refusal lists the sheets."""

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.sheet_lookup import _worksheet_named

_WORKBOOK = """<workbook>
  <worksheets>
    <worksheet name='sales'><table /></worksheet>
    <worksheet name='Sales'><table /></worksheet>
    <worksheet name='Map'><table /></worksheet>
  </worksheets>
  <stories>
    <story name='Story 1'><worksheet name='Inside' /></story>
  </stories>
</workbook>"""


@pytest.fixture
def root() -> etree._Element:
    """Worksheets 'sales', 'Sales' and 'Map'; a story holds a nested 'Inside'."""
    return etree.fromstring(_WORKBOOK)


@pytest.mark.parametrize("name", ["sales", "Sales"])
def test_exact_match_wins_over_a_case_variant(root: etree._Element, name: str) -> None:
    assert _worksheet_named(root, name).get("name") == name


def test_case_insensitive_fallback(root: etree._Element) -> None:
    assert _worksheet_named(root, "MAP").get("name") == "Map"


@pytest.mark.parametrize("name", ["Nope", "Inside"])
def test_refusal_lists_the_sheets(root: etree._Element, name: str) -> None:
    """A story's nested worksheet is no sheet of its own and is not listed."""
    with pytest.raises(ToolFailure) as caught:
        _worksheet_named(root, name)
    assert str(caught.value) == (
        f"Worksheet '{name}' not found. Available: sales, Sales, Map"
    )


def test_refusal_without_worksheets() -> None:
    with pytest.raises(ToolFailure, match=r"Available: \(none\)$"):
        _worksheet_named(etree.fromstring("<workbook />"), "Sheet 1")
