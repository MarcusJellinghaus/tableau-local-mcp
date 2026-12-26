"""Start the Hyper engine and resolve .hyper extracts."""

import atexit
import os
import shutil
import tempfile
import zipfile

from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import HyperException, HyperProcess, Telemetry

from tableau_local_mcp.state import FileStamp, context
from tableau_local_mcp.workbook_io import _check_path, _file_stamp, _parse_workbook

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


def _extract_names(filepath: str) -> list[str]:
    """The .hyper entry names of a .twbx, in zip order; `[]` for a .hyper file.

    Returns:
        The entry names, or `[]` for a .hyper file.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the path is refused (see `_check_path`), or the .twbx contains
            no .hyper extract.
    """
    filepath = _check_path(filepath)
    if _file_stamp(filepath) is None:
        raise FileNotFoundError(f"File not found: {filepath}")
    if filepath.lower().endswith(".hyper"):
        return []
    with zipfile.ZipFile(filepath, "r") as z:
        names = z.namelist()
    hyper_names = [n for n in names if n.endswith(".hyper")]
    if not hyper_names:
        raise ValueError(
            f"No .hyper extract found inside '{os.path.basename(filepath)}'. "
            f"This workbook may use a live connection instead of an extract. "
            f"Contents: {', '.join(names[:10])}"
        )
    return hyper_names


def _datasource_labels(filepath: str) -> dict[str, list[str]]:
    """Map each connection `dbname`, backslashes made forward slashes, to the captions of the top-level datasources using it.

    Returns:
        The map; `{}` when the workbook has no .twb entry or it cannot be parsed.
    """
    try:
        root = _parse_workbook(filepath).getroot()
    except ToolFailure:
        return {}
    labels: dict[str, list[str]] = {}
    for ds in root.findall("./datasources/datasource"):
        caption = ds.get("caption") or ds.get("name", "")
        dbnames = {
            c.get("dbname", "").replace("\\", "/") for c in ds.iter("connection")
        }
        for dbname in sorted(dbnames - {""}):
            labels.setdefault(dbname, []).append(caption)
    return labels


def _extract_label(entry: str, labels: dict[str, list[str]]) -> str:
    """The entry name in quotes, followed by the datasources that use it when known.

    Returns:
        E.g. `'Data/Extracts/a.hyper' (Orders, People)` or `'Data/Extracts/a.hyper'`.
    """
    captions = labels.get(entry)
    if captions:
        return f"'{entry}' ({', '.join(captions)})"
    return f"'{entry}'"


def _resolve_hyper_path(filepath: str, extract_name: str | None = None) -> str:
    """Resolve a .hyper or .twbx path to the actual .hyper file path.

    For a .twbx, unpacks only the chosen entry: `extract_name`, or the only extract
    when there is one (see `_unpack`). A missing file raises FileNotFoundError
    (from `_extract_names` and `_stamp_of`).

    Returns:
        The path of the .hyper file.

    Raises:
        ValueError: If the path is refused (see `_check_path`), the .twbx contains
            no .hyper extract, holds several and no `extract_name` is given, holds none
            of that name, or `extract_name` is given for a .hyper file.
    """
    names = _extract_names(filepath)
    path = _check_path(filepath)
    base = os.path.basename(path)
    if not names:
        if extract_name is not None:
            raise ValueError(
                f"extract_name applies only to a .twbx; '{base}' is a .hyper file"
            )
        return path
    if extract_name is None and len(names) > 1:
        labels = _datasource_labels(path)
        raise ValueError(
            f"'{base}' holds {len(names)} extracts; set extract_name to one of: "
            + ", ".join(_extract_label(n, labels) for n in names)
        )
    if extract_name is not None and extract_name not in names:
        labels = _datasource_labels(path)
        raise ValueError(
            f"No extract named '{extract_name}' in '{base}'. Available: "
            + ", ".join(_extract_label(n, labels) for n in names)
        )
    return _unpack(path, _stamp_of(path), extract_name or names[0])


def _stamp_of(path: str) -> FileStamp:
    """The stamp of a checked path, for `_unpack`.

    Returns:
        The file's stamp.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    stamp = _file_stamp(path)
    if stamp is None:
        raise FileNotFoundError(f"File not found: {path}")
    return stamp


def _unpack(filepath: str, stamp: FileStamp, entry: str) -> str:
    """Unpack one .hyper entry of a .twbx, cached, into its own subfolder of the workbook's folder.

    Each workbook gets one folder in the server's temp folder, because entry names
    repeat across workbooks; each entry gets its own subfolder in it, because
    `ZipFile.extract` cleans names, so `../a.hyper` and `a.hyper` would land on one
    file. When the .twbx changed on disk, or its folder is gone, the whole folder
    is deleted and the cache entry starts empty.

    Returns:
        The path of the unpacked .hyper file.
    """
    cached = context.hyper_extracts.get(filepath)
    if cached is None or cached[0] != stamp or not os.path.isdir(cached[1]):
        if cached is not None:
            shutil.rmtree(cached[1], ignore_errors=True)
        cached = (stamp, tempfile.mkdtemp(dir=_server_temp_dir()), {})
        context.hyper_extracts[filepath] = cached
    paths = cached[2]
    if entry not in paths or not os.path.isfile(paths[entry]):
        with zipfile.ZipFile(filepath, "r") as z:
            # extract() cleans "..", drive letters and a leading "/" from the entry
            # name, so its returned path stays inside the folder; a raw join would not.
            paths[entry] = z.extract(entry, tempfile.mkdtemp(dir=cached[1]))
    return paths[entry]
