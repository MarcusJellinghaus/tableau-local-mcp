"""Start the Hyper engine and resolve .hyper extracts."""

import os
import tempfile
import zipfile

from tableauhyperapi import HyperProcess, Telemetry

from tableau_local_mcp.state import _hyper_extract_cache, _hyper_extract_mtime_cache
from tableau_local_mcp.workbook_io import _mtime_ns

# Writable temp directory for Hyper engine logs
_hyper_log_dir: str | None = None


def _get_hyper_process() -> HyperProcess:
    """Create a HyperProcess with a writable log directory.

    The Hyper engine needs to write log files, so we point it to a temp dir.

    Returns:
        The started HyperProcess.
    """
    global _hyper_log_dir  # noqa: PLW0603  # created on first use, then shared by every Hyper start
    if _hyper_log_dir is None or not os.path.exists(_hyper_log_dir):
        _hyper_log_dir = tempfile.mkdtemp(prefix="hyper_logs_")
    return HyperProcess(
        telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
        parameters={"log_dir": _hyper_log_dir},
    )


def _resolve_hyper_path(filepath: str) -> str:
    """Resolve a .hyper or .twbx path to the actual .hyper file path.

    For .twbx files, extracts the .hyper file to a temp directory (cached).
    The extract is taken again when the .twbx changed on disk.

    Returns:
        The path of the .hyper file.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the .twbx contains no .hyper extract.
    """
    filepath = os.path.expanduser(filepath)
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    if filepath.endswith(".hyper"):
        return filepath

    # .twbx — extract the .hyper file
    mtime = _mtime_ns(filepath)
    if mtime is None:
        raise FileNotFoundError(f"File not found: {filepath}")
    if filepath in _hyper_extract_cache:
        cached = _hyper_extract_cache[filepath]
        if os.path.exists(cached) and _hyper_extract_mtime_cache[filepath] == mtime:
            return cached

    with zipfile.ZipFile(filepath, "r") as z:
        hyper_names = [n for n in z.namelist() if n.endswith(".hyper")]
        if not hyper_names:
            raise ValueError(
                f"No .hyper extract found inside '{os.path.basename(filepath)}'. "
                f"This workbook may use a live connection instead of an extract. "
                f"Contents: {', '.join(z.namelist()[:10])}"
            )
        tmpdir = tempfile.mkdtemp(prefix="tableau_hyper_")
        z.extract(hyper_names[0], tmpdir)
        hyper_path = os.path.join(tmpdir, hyper_names[0])
        _hyper_extract_cache[filepath] = hyper_path
        _hyper_extract_mtime_cache[filepath] = mtime
        return hyper_path
