"""Start the Hyper engine and resolve .hyper extracts."""

import atexit
import os
import shutil
import tempfile
import zipfile
from datetime import date
from pathlib import Path

from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperException,
    HyperProcess,
    Inserter,
    Nullability,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

from tableau_local_mcp.state import FileStamp, context
from tableau_local_mcp.workbook_io import (
    _UNREADABLE,
    _check_path,
    _file_stamp,
    _parse_workbook,
    _unreadable,
)

# The server's temp folder for Hyper logs and extracts; created on first use
_temp_dir: str | None = None
# How often _get_hyper_process tries to start Hyper before it gives up
_HYPER_START_ATTEMPTS = 3
# The file types of the Hyper tools, lower case, for `_check_path`
_HYPER_TYPES = (".hyper", ".twbx")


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
    `_HYPER_START_ATTEMPTS` times.

    Returns:
        The started HyperProcess.

    Raises:
        ToolFailure: If the last attempt fails too: Hyper failed to start, which says
            nothing about the file the caller named. The server's temp folder is left
            out of Hyper's message.
    """
    temp = _server_temp_dir()
    log_dir = os.path.join(temp, "logs")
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
    try:
        return HyperProcess(
            telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters=settings
        )
    except HyperException as e:
        text = str(e).replace(temp, "<temp>").replace(temp.replace("\\", "/"), "<temp>")
        raise ToolFailure(f"Hyper failed to start: {text}") from e


def _hyper_failure(
    exc: HyperException,
    given: str,
    extract: str | None,
    *paths: str,
    query: bool = False,
) -> ToolFailure:
    """Hyper's message, naming the given file and extract instead of the paths used.

    Hyper writes a path into its message as it was passed; each of `paths` (the checked,
    unpacked or copied file) is replaced by `given`, in its own and in forward-slash
    spelling, so no temp folder reaches the caller. Empty paths are skipped. With
    `query`, the file was opened and the SQL failed, so the message does not say that
    the file can't be read.

    Returns:
        The failure to raise.
    """
    text = str(exc)
    for path in filter(None, paths):
        text = text.replace(path, given).replace(path.replace("\\", "/"), given)
    where = f"'{given}'" + (f", extract '{extract}'" if extract else "")
    if query:
        return ToolFailure(f"The query on {where} failed: {text}")
    return ToolFailure(f"Hyper could not read {where}: {text}")


def _extract_bytes(
    given: str,
    names: list[str],
    types: list[str],
    rows: list[tuple[str | float | date | None, ...]],
) -> bytes:
    """Return the bytes of a new .hyper file with the rows in table "Extract"."Extract".

    One nullable column per name, in the given order: `date` is DATE, `real` DOUBLE and
    `string` TEXT collated `en_GB`. The file is built in its own folder in the server's
    temp folder, read after the connection is closed, and the folder is deleted also
    after an error. `given` is the target workbook as the caller wrote it; the failure
    names it.

    Returns:
        The bytes of the .hyper file.

    Raises:
        ToolFailure: If Hyper fails while building the file; the message holds no path,
            so no temporary folder reaches the caller.
    """
    sql = {"date": SqlType.date(), "real": SqlType.double(), "string": SqlType.text()}
    columns = [
        TableDefinition.Column(
            name,
            sql[kind],
            Nullability.NULLABLE,
            collation="en_GB" if kind == "string" else None,
        )
        for name, kind in zip(names, types, strict=True)
    ]
    table = TableDefinition(TableName("Extract", "Extract"), columns)
    with tempfile.TemporaryDirectory(
        dir=_server_temp_dir(), ignore_cleanup_errors=True
    ) as folder:
        path = os.path.join(folder, "extract.hyper")
        try:
            with (
                _get_hyper_process() as hyper,
                Connection(hyper.endpoint, path, CreateMode.CREATE_AND_REPLACE) as conn,
            ):
                conn.catalog.create_schema("Extract")
                conn.catalog.create_table(table)
                with Inserter(conn, table) as inserter:
                    inserter.add_rows(rows)
                    inserter.execute()
        except HyperException:
            raise ToolFailure(
                f"Could not build the extract for '{given}'; nothing was written."
            ) from None
        return Path(path).read_bytes()


def _extract_names(file_path: str) -> list[str]:
    """The .hyper entry names of a .twbx, in zip order; `[]` for a .hyper file.

    Returns:
        The entry names, or `[]` for a .hyper file.

    Raises:
        ToolFailure: If the path is refused (see `_check_path`), the file does not
            exist or can't be read, or the .twbx contains no .hyper extract; the
            message says why.
    """
    given = file_path
    file_path = _check_path(file_path, _HYPER_TYPES)
    if _file_stamp(file_path) is None:
        raise ToolFailure(f"File not found: {given}")
    if file_path.lower().endswith(".hyper"):
        return []
    try:
        with zipfile.ZipFile(file_path, "r") as z:
            names = z.namelist()
    except _UNREADABLE as e:
        failure = _unreadable(given, e)
        raise failure from e
    hyper_names = [n for n in names if n.lower().endswith(".hyper")]
    if not hyper_names:
        raise ToolFailure(
            f"No .hyper extract found inside '{os.path.basename(file_path)}'. "
            f"This workbook may use a live connection instead of an extract. "
            f"Contents: {', '.join(names[:10])}"
        )
    return hyper_names


def _datasource_labels(file_path: str) -> dict[str, list[str]]:
    """Map each connection `dbname`, backslashes made forward slashes, to the captions of the top-level datasources using it.

    Returns:
        The map; `{}` when the workbook has no .twb entry or it cannot be parsed.
    """
    try:
        root = _parse_workbook(file_path).getroot()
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


def _resolve_hyper_path(
    file_path: str, extract_name: str | None = None
) -> tuple[str, str | None]:
    """Resolve a .hyper or .twbx path to the actual .hyper file path.

    For a .twbx, unpacks only the chosen entry: `extract_name`, or the only extract
    when there is one (see `_unpack`).

    Returns:
        The .hyper path, and the extract entry (None for a .hyper file).

    Raises:
        ToolFailure: If the path is refused (see `_check_path`), the file does not
            exist or can't be read, the .twbx contains no .hyper extract, holds several
            and no `extract_name` is given, holds none of that name, or `extract_name`
            is given for a .hyper file; the message says why.
    """
    names = _extract_names(file_path)
    path = _check_path(file_path, _HYPER_TYPES)
    base = os.path.basename(path)
    if not names:
        if extract_name is not None:
            raise ToolFailure(
                f"extract_name applies only to a .twbx; '{base}' is a .hyper file"
            )
        return path, None
    if extract_name is None and len(names) > 1:
        labels = _datasource_labels(path)
        raise ToolFailure(
            f"'{base}' holds {len(names)} extracts; set extract_name to one of: "
            + ", ".join(_extract_label(n, labels) for n in names)
        )
    if extract_name is not None and extract_name not in names:
        labels = _datasource_labels(path)
        raise ToolFailure(
            f"No extract named '{extract_name}' in '{base}'. Available: "
            + ", ".join(_extract_label(n, labels) for n in names)
        )
    entry = extract_name or names[0]
    return _unpack(path, _stamp_of(path), entry, file_path), entry


def _stamp_of(path: str) -> FileStamp:
    """The stamp of a checked path, for `_unpack`.

    Returns:
        The file's stamp.

    Raises:
        ToolFailure: If the file does not exist.
    """
    stamp = _file_stamp(path)
    if stamp is None:
        raise ToolFailure(f"File not found: {path}")
    return stamp


def _unpack(file_path: str, stamp: FileStamp, entry: str, given: str) -> str:
    """Unpack one .hyper entry of a .twbx, cached, into its own subfolder of the workbook's folder.

    Each workbook gets one folder in the server's temp folder, because entry names
    repeat across workbooks; each entry gets its own subfolder in it, because
    `ZipFile.extract` cleans names, so `../a.hyper` and `a.hyper` would land on one
    file. When the .twbx changed on disk, or its folder is gone, the whole folder
    is deleted and the cache entry starts empty. A folder that can't be created or an
    entry that can't be unpacked raises ToolFailure (from `_unreadable`), naming
    `given`, the path as the caller gave it.

    Returns:
        The path of the unpacked .hyper file.
    """
    try:
        cached = context.hyper_extracts.get(file_path)
        if cached is None or cached[0] != stamp or not os.path.isdir(cached[1]):
            if cached is not None:
                shutil.rmtree(cached[1], ignore_errors=True)
            cached = (stamp, tempfile.mkdtemp(dir=_server_temp_dir()), {})
            context.hyper_extracts[file_path] = cached
        paths = cached[2]
        if entry not in paths or not os.path.isfile(paths[entry]):
            with zipfile.ZipFile(file_path, "r") as z:
                # extract() cleans "..", drive letters and a leading "/" from the entry
                # name, so its returned path stays inside the folder; a raw join would not.
                paths[entry] = z.extract(entry, tempfile.mkdtemp(dir=cached[1]))
    except _UNREADABLE as e:
        failure = _unreadable(given, e)
        raise failure from e
    return paths[entry]
