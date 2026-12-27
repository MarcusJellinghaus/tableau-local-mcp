"""The fingerprint attributes and manifest entry are found and removed, and nothing else is."""

import pytest
from check_samples import FINGERPRINT_ID, fingerprint, replace_once, sample_xml
from lxml import etree

from tableau_local_mcp.fingerprints import fingerprint_names, remove_fingerprints

_MANIFEST = "<document-format-change-manifest>"


def _root(*replacements: tuple[str, str]) -> etree._Element:
    """Parse the sample XML with each (old, new) applied once."""
    xml = sample_xml()
    for old, new in replacements:
        xml = replace_once(xml, old, new)
    return etree.fromstring(xml.encode("utf-8"))


def test_clean_sample_has_no_fingerprint() -> None:
    root = _root()
    assert fingerprint_names(root) == []
    assert remove_fingerprints(root) == 0


@pytest.mark.parametrize("prefixed", [True, False])
def test_all_names_found_and_removed(prefixed: bool) -> None:
    root = _root(*fingerprint(prefixed=prefixed))
    names = fingerprint_names(root)
    assert len(names) == 9
    assert all(FINGERPRINT_ID not in name for name in names)
    assert remove_fingerprints(root) == 9
    assert fingerprint_names(root) == []
    assert fingerprint_names(etree.fromstring(etree.tostring(root))) == []


def test_manifest_stays_when_emptied() -> None:
    root = _root(*fingerprint())
    remove_fingerprints(root)
    assert root.find("document-format-change-manifest") is not None


def test_false_prefix_matched() -> None:
    prefix = "_.fcp.WorkbookFingerprinting.false..."
    root = _root(
        ("<workbook ", f"<workbook {prefix}machine-id='{FINGERPRINT_ID}' "),
        (_MANIFEST, f"{_MANIFEST}<{prefix}WorkbookFingerprinting />"),
    )
    assert fingerprint_names(root) == [
        f"{prefix}machine-id",
        f"{prefix}WorkbookFingerprinting",
    ]
    assert remove_fingerprints(root) == 2


def test_other_fcp_names_stay() -> None:
    other = "_.fcp.ObjectModelEncapsulateLegacy.true...machine-id"
    root = _root(
        ("<workbook ", f"<workbook {other}='x' "),
        (
            _MANIFEST,
            f"{_MANIFEST}<_.fcp.SomethingElse.true...WorkbookFingerprinting />",
        ),
        (_MANIFEST, f"{_MANIFEST}<WorkbookFingerprintingExtra />"),
    )
    assert fingerprint_names(root) == []
    assert remove_fingerprints(root) == 0
    assert root.get(other) == "x"
    manifest = root.find("document-format-change-manifest")
    assert manifest is not None
    assert manifest.find("WorkbookFingerprintingExtra") is not None


def test_names_off_the_root_stay() -> None:
    root = _root(
        (
            _MANIFEST,
            f"{_MANIFEST}<ManifestGroup><WorkbookFingerprinting /></ManifestGroup>",
        ),
    )
    manifest = root.find("document-format-change-manifest")
    assert manifest is not None
    manifest.set("machine-id", FINGERPRINT_ID)
    assert fingerprint_names(root) == []
    assert remove_fingerprints(root) == 0
    assert manifest.get("machine-id") == FINGERPRINT_ID
    assert manifest.find("ManifestGroup/WorkbookFingerprinting") is not None


def test_comment_in_manifest_skipped() -> None:
    root = _root(
        (_MANIFEST, f"{_MANIFEST}<!-- note --><WorkbookFingerprinting />"),
    )
    assert fingerprint_names(root) == ["WorkbookFingerprinting"]
    assert remove_fingerprints(root) == 1
