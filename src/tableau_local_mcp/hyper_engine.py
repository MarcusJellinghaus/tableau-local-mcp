"""Start the Hyper engine and resolve .hyper extracts."""

import atexit
import contextlib
import os
import shutil
import tempfile
import zipfile

from tableauhyperapi import HyperException, HyperProcess, Telemetry

from tableau_local_mcp.state import context
from tableau_local_mcp.workbook_io import _check_path, _file_stamp

# The server's temp folder for Hyper logs and extracts; created on first use
_temp_dir: str | None = None
# How often _get_hyper_process tries to start Hyper before it gives up
_HYPER_START_ATTEMPTS = 3


def _server_temp_dir() -> str:
    """The server's temp folder (`tableau_local_mcp_*`), created on first use and deleted on exit through atexit.

    A folder deleted while the server runs is created again, with its own atexit entry.

    Returns:
        The path of the folder.
    """
    global _temp_dir  # noqa: PLW0603  # created on first use, then shared by every caller
    if _temp_dir is None or not os.path.isdir(_temp_dir):
        _temp_dir = tempfile.mkdtemp(prefix="tableau_local_mcp_")
        atexit.register(shutil.rmtree, _temp_dir, ignore_errors=True)
    return _temp_dir


def _get_hyper_process(parameters: dict[str, str] | None = None) -> HyperProcess:
    """Create a HyperProcess with a writable log directory.

    The Hyper engine needs to write log files, so we point it to `logs` in the
    server's temp folder. `parameters` are extra Hyper settings, added to `log_dir`.

    On Windows, hyperd now and then exits during startup (exit code 0xC0000409)
    for no reason in our control, so a failed start is tried up to
    `_HYPER_START_ATTEMPTS` times; the last attempt's HyperException propagates.

    Returns:
        The started HyperProcess.
    """
    log_dir = os.path.join(_server_temp_dir(), "logs")
    os.makedirs(log_dir, exist_ok=True)
    settings = {"log_dir": log_dir, **(parameters or {})}
    for _ in range(_HYPER_START_ATTEMPTS - 1):
        try:
            return HyperProcess(
                telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                parameters=settings,
            )
        except HyperException:
            continue
    return HyperProcess(
        telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters=settings
    )


def _resolve_hyper_path(filepath: str) -> str:
    """Resolve a .hyper or .twbx path to the actual .hyper file path.

    For .twbx files, extracts the .hyper file into its own subfolder of the
    server's temp folder (cached), because entry names can repeat across
    workbooks. The extract is taken again when the .twbx changed on disk, and
    the old extract file is deleted first.

    Returns:
        The path of the .hyper file.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the path is refused (see `_check_path`), or the .twbx contains
            no .hyper extract.
    """
    filepath = _check_path(filepath)
    stamp = _file_stamp(filepath)
    if stamp is None:
        raise FileNotFoundError(f"File not found: {filepath}")

    if filepath.lower().endswith(".hyper"):
        return filepath

    # .twbx — extract the .hyper file
    cached = context.hyper_extracts.get(filepath)
    if cached is not None:
        if cached[1] == stamp and os.path.exists(cached[0]):
            return cached[0]
        with contextlib.suppress(OSError):
            os.remove(cached[0])

    with zipfile.ZipFile(filepath, "r") as z:
        hyper_names = [n for n in z.namelist() if n.endswith(".hyper")]
        if not hyper_names:
            raise ValueError(
                f"No .hyper extract found inside '{os.path.basename(filepath)}'. "
                f"This workbook may use a live connection instead of an extract. "
                f"Contents: {', '.join(z.namelist()[:10])}"
            )
        tmpdir = tempfile.mkdtemp(dir=_server_temp_dir())
        # extract() cleans "..", drive letters and a leading "/" from the entry name,
        # so its returned path stays inside tmpdir; a raw join of the name would not.
        hyper_path = z.extract(hyper_names[0], tmpdir)
        context.hyper_extracts[filepath] = (hyper_path, stamp)
        return hyper_path
