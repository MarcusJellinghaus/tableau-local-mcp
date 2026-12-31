"""Tests for the shared input models and path types in models_common.py."""

from tableau_local_mcp.tools.workbook import SetDatasourceCaptionInput


def test_workbook_path_strips_without_str_strip_whitespace() -> None:
    """`WorkbookPath` strips the path itself, so models that keep other strings as given still get a clean path."""
    assert "str_strip_whitespace" not in SetDatasourceCaptionInput.model_config
    params = SetDatasourceCaptionInput.model_validate(
        {"file_path": " a.twb ", "data_source_name": " Sales ", "new_caption": "X"}
    )

    assert params.file_path == "a.twb"
    assert params.data_source_name == " Sales "
