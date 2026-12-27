"""find_fingerprints and strip_fingerprints on .twb and .twbx files on disk."""

import io
import os
import shutil
import stat
import zipfile
from pathlib import Path
from typing import Any

import pytest
from check_samples import (
    FINGERPRINT_ID,
    SAMPLE,
    Damage,
    fingerprint,
    replace_once,
    sample_xml,
)
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import workbook_io
from tableau_local_mcp.workbook_io import (
    _read_twb_bytes,
    find_fingerprints,
    strip_fingerprints,
)

_OTHER = "_.fcp.ObjectModelEncapsulateLegacy.true...machine-id"
_MANIFEST = "document-format-change-manifest"


def _root(path: Path) -> etree._Element:
    """Parse the workbook XML of a .twb or .twbx."""
    return etree.parse(io.BytesIO(_read_twb_bytes(str(path)))).getroot()


def _temp_files(folder: Path) -> list[Path]:
    """The temp files a write leaves next to the workbook."""
    return list(folder.glob("~*.tmp"))


def test_clean_sample_has_no_fingerprint() -> None:
    assert find_fingerprints(SAMPLE) == []


@pytest.mark.parametrize("prefixed", [True, False])
def test_twbx_fingerprint_found_and_stripped(damage: Damage, prefixed: bool) -> None:
    path = damage(*fingerprint(prefixed=prefixed))
    with zipfile.ZipFile(path) as archive:
        names_before = archive.namelist()

    found = find_fingerprints(path)
    assert len(found) == 9
    assert all(FINGERPRINT_ID not in name for name in found)
    assert strip_fingerprints(path) == 9

    assert find_fingerprints(path) == []
    assert _root(path).tag == "workbook"
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == names_before
    assert not _temp_files(path.parent)


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("prefixed", [True, False])
def test_twb_fingerprint_found_and_stripped(
    tmp_path: Path, prefixed: bool, newline: str
) -> None:
    xml = sample_xml()
    for old, new in fingerprint(prefixed=prefixed):
        xml = replace_once(xml, old, new)
    path = tmp_path / "wb.twb"
    path.write_bytes(xml.replace("\r\n", "\n").replace("\n", newline).encode("utf-8"))

    found = find_fingerprints(path)
    assert len(found) == 9
    assert all(FINGERPRINT_ID not in name for name in found)
    assert strip_fingerprints(str(path)) == 9

    assert find_fingerprints(path) == []
    data = path.read_bytes()
    assert (b"\r\n" in data) == (newline == "\r\n")
    assert _root(path).tag == "workbook"
    assert not _temp_files(tmp_path)


def test_other_fcp_names_survive(damage: Damage) -> None:
    clean_manifest = etree.fromstring(sample_xml().encode("utf-8")).find(_MANIFEST)
    assert clean_manifest is not None
    manifest_tags = [str(child.tag) for child in clean_manifest]
    path = damage(
        ("<workbook ", f"<workbook {_OTHER}='x' "),
        *fingerprint(),
    )

    assert strip_fingerprints(path) == 9

    root = _root(path)
    assert root.get(_OTHER) == "x"
    manifest = root.find(_MANIFEST)
    assert manifest is not None
    assert [str(child.tag) for child in manifest] == manifest_tags


def test_strip_clean_file_writes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "clean.twbx"
    shutil.copy2(SAMPLE, path)
    before = path.read_bytes()
    mtime_ns = path.stat().st_mtime_ns

    assert strip_fingerprints(path) == 0

    assert path.read_bytes() == before
    assert path.stat().st_mtime_ns == mtime_ns
    assert [p.name for p in tmp_path.iterdir()] == ["clean.twbx"]


def test_strip_refuses_file_changed_between_read_and_write(
    damage: Damage, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = damage(*fingerprint())
    changed = path.read_bytes() + b"changed elsewhere"
    write_temp = workbook_io._write_temp

    def _write_then_change(*args: Any) -> str:
        tmp = write_temp(*args)
        path.write_bytes(changed)
        return tmp

    monkeypatch.setattr(workbook_io, "_write_temp", _write_then_change)
    with pytest.raises(ToolFailure, match="changed on disk"):
        strip_fingerprints(path)

    assert path.read_bytes() == changed
    assert not _temp_files(path.parent)


def test_strip_read_only_file_is_refused(damage: Damage) -> None:
    path = damage(*fingerprint())
    before = path.read_bytes()
    os.chmod(path, stat.S_IREAD)
    try:
        with pytest.raises(PermissionError, match="read-only"):
            strip_fingerprints(path)
    finally:
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)

    assert path.read_bytes() == before
    assert not _temp_files(path.parent)
