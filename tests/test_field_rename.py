"""Tests for the URL action placeholders and the rename of a field's caption."""

import re

import pytest

from tableau_local_mcp.field_rename import _link_captions, _placeholder_re


@pytest.mark.parametrize(
    "text",
    [
        "<Region>",
        "<[Region]>",
        "<ATTR(Region)>",
        "<ATTR([Region])>",
        "%3CRegion%3E",
        "%3C%5BRegion%5D%3E",
        "%3cATTR%28Region%29%3e",
    ],
)
def test_placeholder_forms(text: str) -> None:
    found = _placeholder_re(re.escape("Region")).search(f"https://x/?r={text}&s=1")
    assert found is not None
    assert found["name"] == "Region"


@pytest.mark.parametrize(
    "text",
    ["<[federated.x].[none:Region:nk]>", "<Regions>", "<[ds].[Region]~na>"],
)
def test_placeholder_no_match(text: str) -> None:
    assert _placeholder_re(re.escape("Region")).search(text) is None


def test_link_captions() -> None:
    captions = _link_captions("https://x/?r=<[Region]>&s=%3CATTR(Sales)%3E")
    assert captions == ["Region", "Sales", "ATTR(Sales)"]


def test_link_captions_name_with_parentheses() -> None:
    assert "Sales (EUR)" in _link_captions("https://x/?r=<Sales (EUR)>")
    assert "Profit(%)" in _link_captions("https://x/?r=<Profit(%)>")


def test_link_captions_each_name_once() -> None:
    captions = _link_captions("https://x/?a=<Region>&b=<[Region]>&c=%3CRegion%3E")
    assert captions == ["Region"]
