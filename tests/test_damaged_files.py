"""A damaged workbook is a tool failure that names the file as the caller gave it."""

import asyncio
import os
import tempfile
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import MINIMAL_TWB
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import hyper_engine
from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import hyper, workbook

# Each level repeats the one below ten times: lxml refuses the document as a whole.
_ENTITY_BOMB = (
    "<?xml version='1.0'?>\n<!DOCTYPE workbook [\n"
    "<!ENTITY e0 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'>\n"
    + "".join(f"<!ENTITY e{i} '{f'&e{i - 1};' * 10}'>\n" for i in range(1, 10))
    + "]>\n<workbook>&e9;</workbook>\n"
)


def _list_fields(filepath: str) -> str:
    reply: str = asyncio.run(
        workbook.tableau_list_fields(DatasourceSelector(filepath=filepath))
    )
    return reply


def _assert_unreadable(filepath: str, reason: str) -> ToolFailure:
    """Listing the fields fails, naming `filepath` as given, with lxml's reason only.

    Returns:
        The raised failure.
    """
    with pytest.raises(ToolFailure) as info:
        _list_fields(filepath)
    message = str(info.value)
    assert message.startswith(f"Could not read '{filepath}': "), message
    assert reason in message, message
    assert "<string>" not in message, message
    return info.value


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        pytest.param(b"", "Document is empty", id="empty"),
        pytest.param(b"<workbook><datasources></workbook>", "mismatch", id="broken"),
        pytest.param(
            _ENTITY_BOMB.encode(), "entity amplification", id="entity_expansion"
        ),
    ],
)
def test_damaged_twb(tmp_path: Path, content: bytes, reason: str) -> None:
    (tmp_path / "damaged.twb").write_bytes(content)

    _assert_unreadable("damaged.twb", reason)


def test_twbx_that_is_no_zip(tmp_path: Path) -> None:
    (tmp_path / "damaged.twbx").write_bytes(b"not a zip archive")

    _assert_unreadable("damaged.twbx", "not a zip file")


def test_twbx_without_twb_entry(tmp_path: Path, make_twbx: Callable[..., Path]) -> None:
    make_twbx(tmp_path / "damaged.twbx", {"Image/logo.txt": b"keep me"}, twb=None)

    _assert_unreadable("damaged.twbx", "it holds no .twb file")


def test_twbx_with_corrupt_twb_entry(tmp_path: Path) -> None:
    path = tmp_path / "damaged.twbx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("damaged.twb", MINIMAL_TWB * 20)
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo("damaged.twb")
    data = bytearray(path.read_bytes())
    # The local header is 30 bytes, then the name and the extra field, then the data.
    start = info.header_offset + 30 + len(info.filename) + len(info.extra)
    middle = start + info.compress_size // 2
    for i in range(middle, middle + 8):
        data[i] ^= 0xFF
    path.write_bytes(bytes(data))

    failure = _assert_unreadable("damaged.twbx", "")
    assert isinstance(failure.__cause__, (zlib.error, zipfile.BadZipFile))


def test_twbx_with_damaged_extract(
    tmp_path: Path, make_twbx: Callable[..., Path]
) -> None:
    """Hyper's message names the .twbx and the entry as given, not the unpacked copy."""
    entry = "Data/Extracts/damaged.hyper"
    make_twbx(tmp_path / "damaged.twbx", {entry: b"not a hyper file" * 20})

    with pytest.raises(ToolFailure) as info:
        asyncio.run(
            hyper.tableau_describe_hyper_table(
                hyper.HyperTableInput(filepath="damaged.twbx")
            )
        )

    message = str(info.value)
    assert message.startswith(
        f"Hyper could not read 'damaged.twbx', extract '{entry}': "
    ), message
    temp = hyper_engine._server_temp_dir()
    assert temp not in message, message
    assert temp.replace("\\", "/") not in message, message


def test_extract_folder_that_cant_be_created_hides_temp_path(
    tmp_path: Path, make_twbx: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An OSError while unpacking names the given file and the OS reason, not the folder."""
    make_twbx(tmp_path / "demo.twbx", {"Data/Extracts/a.hyper": b"x"})
    temp = hyper_engine._server_temp_dir()

    def _fail_mkdtemp(**kwargs: str) -> str:
        folder = kwargs.get("dir", temp)
        raise OSError(28, "No space left on device", os.path.join(folder, "x"))

    monkeypatch.setattr(tempfile, "mkdtemp", _fail_mkdtemp)
    with pytest.raises(ToolFailure) as info:
        asyncio.run(
            hyper.tableau_describe_hyper_table(
                hyper.HyperTableInput(filepath="demo.twbx")
            )
        )

    message = str(info.value)
    assert message == "Could not read 'demo.twbx': No space left on device", message
    assert temp not in message, message
