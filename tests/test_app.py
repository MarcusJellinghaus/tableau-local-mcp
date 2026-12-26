"""Unit tests of the helpers in `app.py`."""

import pytest

from tableau_local_mcp.app import _client_description

INDENTED = """List all tables in a Hyper file.

    Args:
        params (HyperFileInput): The extract to read.

    Returns:
        str: One line per table.
    """

DEDENTED = """List all tables in a Hyper file.

Args:
    params (HyperFileInput): The extract to read.

Returns:
    str: One line per table.
"""


@pytest.mark.parametrize(
    ("doc", "expected"),
    [
        pytest.param(INDENTED, "List all tables in a Hyper file.", id="indented"),
        pytest.param(DEDENTED, "List all tables in a Hyper file.", id="dedented"),
        pytest.param(
            """Save the workbook.

            Raises:
                OSError: The file can't be written.
            """,
            "Save the workbook.",
            id="raises",
        ),
        pytest.param(
            """Add a field.

            Args:
                params: The field.

                    Its name must be unique.

            The field is added at the end.
            """,
            "Add a field.\n\nThe field is added at the end.",
            id="blank-line-inside-section-and-text-after",
        ),
        pytest.param(
            """Returns the fields of a datasource.

            Args:
                params: The datasource.
            """,
            "Returns the fields of a datasource.",
            id="returns-sentence-stays",
        ),
        pytest.param(
            """Set the tooltip.

            Examples:
                tooltip_lines: ["Sales: <SUM(Sales)>"]

            Args:
                params: The tooltip.
            """,
            'Set the tooltip.\n\nExamples:\n    tooltip_lines: ["Sales: <SUM(Sales)>"]',
            id="examples-stay",
        ),
        pytest.param(
            """
            List the worksheets.

                One line per worksheet.
            """,
            "List the worksheets.\n\n    One line per worksheet.",
            id="no-sections",
        ),
    ],
)
def test_client_description(doc: str, expected: str) -> None:
    assert _client_description(doc) == expected
