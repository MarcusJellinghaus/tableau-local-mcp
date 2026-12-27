"""A file only huge_tree can read is a warning: the server's parser refuses it."""

from pathlib import Path

import pytest
from check_samples import Damage, sample_xml, write_sample

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.run import check_file

# Over libxml2's 10,000,000-character limit; built here, never committed
BIG = "x" * 10_000_001
THUMBNAIL = "<thumbnail height='248' name='Sheet 1' width='288'>"
CAPTION = "caption='demo'"
END = "</workbook>"


def _kinds(found: list[Finding], kind: str) -> list[Finding]:
    return [f for f in found if f.kind == kind]


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        (THUMBNAIL, f"{THUMBNAIL}<![CDATA[{BIG}]]>", "CData section too big"),
        (CAPTION, f"caption='{BIG}'", "AttValue length too long"),
        (END, f"<!--{BIG}-->{END}", "Comment too big"),
        # Joined with the thumbnail's line-broken text into one node over the limit
        (THUMBNAIL, f"{THUMBNAIL}{BIG}", "xmlSAX2Characters: huge text node"),
    ],
    ids=["cdata", "attribute", "comment", "joined-text"],
)
def test_value_over_the_limit_is_a_warning(
    damage: Damage, old: str, new: str, reason: str
) -> None:
    found = check_file(damage((old, new)))
    (finding,) = _kinds(found, "server-refuses")
    assert finding.severity == "warning"
    assert finding.owner == "workbook"
    assert finding.message.startswith(f"the server can't read this file: {reason}")
    assert _kinds(found, "unreadable") == []


def test_ordinary_text_over_the_limit_is_clean(tmp_path: Path) -> None:
    # The whole thumbnail text in one piece: libxml2 limits only text it joins
    xml = sample_xml()
    start = xml.index(THUMBNAIL) + len(THUMBNAIL)
    end = xml.index("</thumbnail>", start)
    path = write_sample(tmp_path / "copy.twbx", xml[:start] + BIG + xml[end:])
    assert check_file(path) == []


def test_broken_xml_is_unreadable(damage: Damage) -> None:
    found = check_file(damage((END, "")))
    (finding,) = found
    assert finding.severity == "problem"
    assert finding.kind == "unreadable"
    assert _kinds(found, "server-refuses") == []


def test_broken_xml_with_a_big_value_names_the_first_reason(tmp_path: Path) -> None:
    path = tmp_path / "broken.twb"
    path.write_text(f"<workbook caption='{BIG}'>", encoding="utf-8")
    (finding,) = check_file(path)
    assert finding.kind == "unreadable"
    assert "AttValue length too long" in finding.message
