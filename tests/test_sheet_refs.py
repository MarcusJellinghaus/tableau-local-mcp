"""Unit tests of the shared preview and reply helpers of the rename and remove tools."""

import pytest
from lxml import etree

from tableau_local_mcp.sheet_refs import (
    _count,
    _remove_thumbnails,
    _rename_thumbnails,
    _reply,
)


@pytest.mark.parametrize(
    ("n", "noun", "expected"),
    [
        (0, "action", ""),
        (1, "action", "1 action"),
        (2, "dashboard zone", "2 dashboard zones"),
    ],
)
def test_count(n: int, noun: str, expected: str) -> None:
    assert _count(n, noun) == expected


def test_reply_without_items() -> None:
    assert _reply("H", "updated", []) == "H. Not saved yet."


def test_reply_with_only_empty_items() -> None:
    assert _reply("H", "updated", ["", ""]) == "H. Not saved yet."


def test_reply_lists_non_empty_items() -> None:
    reply = _reply("H", "updated", ["window", "", "1 action"])
    assert reply == "H. Also updated: window, 1 action. Not saved yet."


def _workbook(thumbnails: str) -> etree._Element:
    return etree.fromstring(
        "<workbook><worksheets><worksheet name='A'/></worksheets>"
        f"{thumbnails}</workbook>"
    )


def test_deleting_only_thumbnail_removes_thumbnails() -> None:
    root = _workbook("<thumbnails><thumbnail name='B'/></thumbnails>")
    assert _rename_thumbnails(root, "A", "B") is False
    assert root.find("thumbnails") is None


def test_empty_thumbnails_not_emptied_by_call_stays() -> None:
    root = _workbook("<thumbnails/>")
    assert _rename_thumbnails(root, "A", "B") is False
    assert root.find("thumbnails") is not None


def test_renaming_keeps_thumbnails() -> None:
    root = _workbook("<thumbnails><thumbnail name='A'/></thumbnails>")
    assert _rename_thumbnails(root, "A", "B") is True
    assert [t.get("name") for t in root.iter("thumbnail")] == ["B"]


def test_no_thumbnails_creates_none() -> None:
    root = _workbook("")
    assert _rename_thumbnails(root, "A", "B") is False
    assert root.find("thumbnails") is None


def _names(root: etree._Element) -> list[str | None]:
    return [t.get("name") for t in root.iter("thumbnail")]


def test_remove_deletes_exact_names_only() -> None:
    root = _workbook(
        "<thumbnails><thumbnail name='A'/><thumbnail name='a'/>"
        "<thumbnail name='B'/><thumbnail name='A'/><thumbnail name='C'/></thumbnails>"
    )
    assert _remove_thumbnails(root, ["A", "B", "D"]) == {"A", "B"}
    assert _names(root) == ["a", "C"]


def test_remove_last_thumbnail_removes_thumbnails() -> None:
    root = _workbook("<thumbnails><thumbnail name='A'/></thumbnails>")
    assert _remove_thumbnails(root, ["A"]) == {"A"}
    assert root.find("thumbnails") is None


def test_remove_keeps_empty_thumbnails_it_did_not_empty() -> None:
    root = _workbook("<thumbnails/>")
    assert _remove_thumbnails(root, ["A"]) == set()
    assert root.find("thumbnails") is not None


def test_remove_without_thumbnails_creates_none() -> None:
    root = _workbook("")
    assert _remove_thumbnails(root, ["A"]) == set()
    assert root.find("thumbnails") is None
