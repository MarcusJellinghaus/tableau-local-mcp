"""Start the Hyper engine and resolve .hyper extracts."""

import os
import tempfile
import zipfile

from tableauhyperapi import HyperException, HyperProcess, Telemetry

from tableau_local_mcp.state import context
from tableau_local_mcp.workbook_io import _check_path, _file_stamp

# Writable temp directory for Hyper engine logs
_hyper_log_dir: str | None = None
# How often _get_hyper_process tries to start Hyper before it gives up
_HYPER_START_ATTEMPTS = 3


def _get_hyper_process(parameters: dict[str, str] | None = None) -> HyperProcess:
    """Create a HyperProcess with a writable log directory.

    The Hyper engine needs to write log files, so we point it to a temp dir.
    `parameters` are extra Hyper settings, added to `log_dir`.

    On Windows, hyperd now and then exits during startup (exit code 0xC0000409)
    for no reason in our control, so a failed start is tried up to
    `_HYPER_START_ATTEMPTS` times; the last attempt's HyperException propagates.

    Returns:
        The started HyperProcess.
    """
    global _hyper_log_dir  # noqa: PLW0603  # created on first use, then shared by every Hyper start
    if _hyper_log_dir is None or not os.path.exists(_hyper_log_dir):
        _hyper_log_dir = tempfile.mkdtemp(prefix="hyper_logs_")
    settings = {"log_dir": _hyper_log_dir, **(parameters or {})}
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

    For .twbx files, extracts the .hyper file to a temp directory (cached).
    The extract is taken again when the .twbx changed on disk.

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
    if cached is not None and cached[1] == stamp and os.path.exists(cached[0]):
        return cached[0]

    with zipfile.ZipFile(filepath, "r") as z:
        hyper_names = [n for n in z.namelist() if n.endswith(".hyper")]
        if not hyper_names:
            raise ValueError(
                f"No .hyper extract found inside '{os.path.basename(filepath)}'. "
                f"This workbook may use a live connection instead of an extract. "
                f"Contents: {', '.join(z.namelist()[:10])}"
            )
        tmpdir = tempfile.mkdtemp(prefix="tableau_hyper_")
        # extract() cleans "..", drive letters and a leading "/" from the entry name,
        # so its returned path stays inside tmpdir; a raw join of the name would not.
        hyper_path = z.extract(hyper_names[0], tmpdir)
        context.hyper_extracts[filepath] = (hyper_path, stamp)
        return hyper_path
