"""Locate, parse and cache Tableau workbooks (.twb/.twbx)."""

import contextlib
import copy
import errno
import hashlib
import io
import os
import shutil
import tempfile
import zipfile
import zlib
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from lxml import etree
from mcp_coder_utils.fs import normalize_path
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.fingerprints import fingerprint_names, remove_fingerprints
from tableau_local_mcp.state import FileStamp, context
from tableau_local_mcp.twb_writer import workbook_bytes, xml_parser

# What reading a .twb or .twbx can raise for a file that is damaged or can't be opened.
_UNREADABLE: tuple[type[Exception], ...] = (
    OSError,
    etree.XMLSyntaxError,
    zipfile.BadZipFile,
    zlib.error,
    RuntimeError,  # encrypted .twbx entry
    NotImplementedError,  # unsupported compression
)
# The same without OSError, which a save reports with its own message. A literal, so
# pylint can tell that it holds exception classes.
_UNREADABLE_ARCHIVE: tuple[type[Exception], ...] = (
    etree.XMLSyntaxError,
    zipfile.BadZipFile,
    zlib.error,
    RuntimeError,  # encrypted .twbx entry
    NotImplementedError,  # unsupported compression
)

# The file types of the workbook tools, lower case
_WORKBOOK_TYPES = (".twb", ".twbx")

# A failed content check in `strip_fingerprints`: unlike a save, it holds no edits in
# memory, so the save's message would be wrong.
_STRIP_CONTENT_CHECK_MESSAGE = (
    "the file without its fingerprint would not have the same content once written; "
    "nothing was written"
)


def _unreadable(given: str, exc: Exception) -> ToolFailure:
    """The failure for a file that can't be read, naming the path as the caller gave it.

    Returns:
        The failure to raise; its reason is lxml's message without the `(<string>, line 1)`
        suffix, an OSError's `strerror` (its class name when it has none), so no resolved
        or temp path reaches the caller, or else the exception's text.
    """
    if isinstance(exc, etree.XMLSyntaxError):
        reason = exc.msg
    elif isinstance(exc, OSError):
        reason = exc.strerror or type(exc).__name__
    else:
        reason = str(exc)
    return ToolFailure(f"Could not read '{given}': {reason}")


@contextlib.contextmanager
def _reading_archive(given: str) -> Iterator[None]:
    """Raise `_unreadable(given, …)` for a damaged-archive error of the reads inside.

    Only for reads of the source workbook during a save: OSError passes through, so the
    save reports it with its own message, and so does everything that is not a read.
    """
    try:
        yield
    except _UNREADABLE_ARCHIVE as e:
        failure = _unreadable(given, e)
        raise failure from e


def _check_path(file_path: str, types: tuple[str, ...] = _WORKBOOK_TYPES) -> str:
    """Resolve a path from the caller to its one cache key, inside the project folder, and check its file type.

    Relative paths count from the project folder. The type is the extension of the
    resolved path, in any letter case; it must be one of `types`. Whether the file
    exists is left to the caller, so a wrong type is reported before a missing file.

    Returns:
        The str of the resolved path.

    Raises:
        ToolFailure: If no project folder is set, or the path is refused (`..`, outside or
            a link leading outside, or it can't be resolved); the message names the path,
            the reason and the project folder once each. Also if the path is a `.bak`
            backup of a workbook or extract, or its type is not in `types` (another
            extension, none, a folder); the message names the path as the caller gave
            it and calls the needed file a workbook, an extract (`.hyper` in `types`)
            or a data file (`.csv` in `types`, where a `.bak` gets this message too).
    """
    project_dir = context.project_dir
    if project_dir is None:
        raise ToolFailure(
            "No project folder is set: start the server with --project-dir <folder>."
        )
    try:
        resolved = str(normalize_path(os.path.expanduser(file_path), project_dir))
    except (ValueError, OSError) as e:
        # normalize_path stays the only check; the reason is read from how it failed.
        # Its own message is left out: it repeats the path, and shows an expanded home
        # folder or the target of a link loop.
        if ".." in Path(file_path).parts:
            reason = "'..' is not allowed"
        elif isinstance(e, OSError) or "\0" in file_path:
            reason = "it can't be resolved"
        else:
            reason = "it lies outside, or a link leads outside"
        raise ToolFailure(
            f"Path '{file_path}' refused: {reason}. "
            f"Use a path relative to the project folder '{project_dir}'."
        ) from e
    # The resolved path: Windows drops trailing dots and spaces, so `a.twb.` is `a.twb`.
    suffix = Path(resolved).suffix.lower()
    if suffix == ".bak" and ".csv" not in types:
        raise ToolFailure(
            f"'{file_path}' is a backup: copy it to a new name with its original "
            "extension (.twb or .twbx) first"
        )
    if suffix not in types:
        if ".hyper" in types:
            noun = "an extract"
        elif ".csv" in types:
            noun = "a data file"
        else:
            noun = "a workbook"
        raise ToolFailure(
            f"'{file_path}' is not {noun}: a {' or '.join(types)} file is needed"
        )
    return resolved


def _twb_entry_name(archive: zipfile.ZipFile) -> str:
    """Return the name of the archive's first .twb entry: the one read and the one a save replaces.

    The extension matches in any letter case; the name comes back as stored, so reading
    and saving use the exact entry name of the archive.

    Raises:
        zipfile.BadZipFile: If the archive contains no .twb entry: a broken package,
            reported like any other unreadable archive.
    """
    for name in archive.namelist():
        if name.lower().endswith(".twb"):
            return name
    raise zipfile.BadZipFile("it holds no .twb file")


def _read_twb_bytes(file_path: str) -> bytes:
    """Return the XML bytes of a .twb, or of the first .twb entry of a .twbx (any letter case of the extension).

    The entry is read in memory, so nothing is extracted to disk. A .twbx without a .twb
    entry raises zipfile.BadZipFile (from `_twb_entry_name`).

    Returns:
        The bytes of the workbook XML.
    """
    if file_path.lower().endswith(".twbx"):
        with zipfile.ZipFile(file_path) as z:
            return z.read(_twb_entry_name(z))
    with open(file_path, "rb") as f:
        return f.read()


def _file_stamp(path: str) -> FileStamp | None:
    """Return (st_mtime_ns, st_size) of the file, or None if it does not exist."""
    try:
        stat = os.stat(path)
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_size


def _tree_hash(tree: etree._ElementTree) -> bytes:
    """Hash the tree, the same way at parse time and when checking for unsaved edits.

    Returns:
        The SHA-256 digest of the serialized tree.
    """
    return hashlib.sha256(etree.tostring(tree)).digest()


def _forget_workbook(file_path: str) -> None:
    """Drop a workbook from the cache, together with its disk state."""
    context.workbooks.pop(file_path, None)
    context.disk_state.pop(file_path, None)


def _discard_edits(file_path: str) -> bool:
    """Drop the cached tree of a workbook and tell whether it held unsaved edits.

    The file is never read or checked, so a changed or removed file is discarded too.

    Args:
        file_path: The cache key, from `_check_path`.

    Returns:
        True when the cached tree differs from the one read from disk.
    """
    cached = context.workbooks.get(file_path)
    edited = (
        cached is not None and _tree_hash(cached) != context.disk_state[file_path][1]
    )
    _forget_workbook(file_path)
    return edited


def _parse_workbook(file_path: str) -> etree._ElementTree:
    """Parse a TWB file, using cache if available.

    The cached tree is reused while the file's stamp (mtime and size) is unchanged, or
    when it holds unsaved edits; otherwise the file is parsed again so external changes
    are seen.

    Returns:
        The parsed workbook tree, possibly from the cache.

    Raises:
        ToolFailure: If the path is refused, the file does not exist, or it can't be read
            or parsed; the message names the path as the caller gave it.
    """
    given = file_path
    file_path = _check_path(file_path)
    stamp = _file_stamp(file_path)
    if file_path in context.workbooks:
        cached = context.workbooks[file_path]
        stored_stamp, stored_hash = context.disk_state[file_path]
        if stamp == stored_stamp or _tree_hash(cached) != stored_hash:
            return cached
        if stamp is None:
            _forget_workbook(file_path)
    if stamp is None:
        raise ToolFailure(f"File not found: {given}")

    try:
        tree = etree.parse(io.BytesIO(_read_twb_bytes(file_path)), xml_parser())
    except _UNREADABLE as e:
        failure = _unreadable(given, e)
        raise failure from e
    context.workbooks[file_path] = tree
    context.disk_state[file_path] = (stamp, _tree_hash(tree))
    return tree


def _store_workbook(file_path: str, tree: etree._ElementTree) -> None:
    """Store a modifying tool's edited copy as the cached workbook, under the cache key of `file_path`."""
    context.workbooks[_check_path(file_path)] = tree


def _parse_workbook_for_edit(file_path: str) -> etree._ElementTree:
    """Return a deep copy of the cached workbook, for a tool that changes it.

    The caller stores the copy with `_store_workbook(path, tree)` only on success, so a call
    that fails or changes nothing leaves the cached workbook as it was.

    Returns:
        An independent copy of the parsed workbook tree.
    """
    return copy.deepcopy(_parse_workbook(file_path))


def _check_unchanged(file_path: str) -> None:
    """Refuse when the file's stamp differs from the one stored at parse time; forgets the cached edits first.

    Raises:
        ToolFailure: If the file changed on disk or was removed since it was read.
    """
    if _file_stamp(file_path) != context.disk_state[file_path][0]:
        _forget_workbook(file_path)
        raise ToolFailure(
            f"'{file_path}' changed on disk since it was read, or was removed. "
            "Nothing was written and the in-memory edits were discarded. "
            "Read the workbook again and redo the changes."
        )


def _write_twbx(file_path: str, given: str, twb_data: bytes, out: BinaryIO) -> None:
    """Write the .twbx archive into `out`: all entries of `file_path` in order, with their metadata and the archive comment; only the .twb that was read gets `twb_data`.

    Each entry is written from a copy of its source `ZipInfo`, so it keeps its timestamp,
    compression, attributes, extra field and comment: the same content gives the same bytes.
    A damaged source archive raises ToolFailure naming `given`, the path as the caller gave
    it; only its reads are converted, not the writes into `out`.
    """
    with _reading_archive(given):
        zin = zipfile.ZipFile(file_path, "r")
    with zin, zipfile.ZipFile(out, "w") as zout:
        zout.comment = zin.comment
        with _reading_archive(given):
            twb_name = _twb_entry_name(zin)
        for item in zin.infolist():
            if item.filename == twb_name:
                data = twb_data
            else:
                with _reading_archive(given):
                    data = zin.read(item)
            # A copy: writestr changes the ZipInfo it gets (sizes, CRC, offset, flags).
            zout.writestr(copy.copy(item), data)


def _make_backup(file_path: str) -> str:
    """Copy `file_path` to a `.bak` next to it that never overwrites an existing file; a partial copy is deleted.

    Returns:
        The backup path.

    Raises:
        OSError: If the copy fails; re-raised after the partial copy is deleted.
    """
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
    backup = f"{file_path}.{stamp}.bak"
    n = 1
    while os.path.exists(backup):
        backup = f"{file_path}.{stamp}_{n}.bak"
        n += 1
    try:
        shutil.copy2(file_path, backup)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(backup)
        raise
    return backup


def _write_temp(
    file_path: str,
    given: str,
    tree: etree._ElementTree,
    content_check_message: str | None = None,
) -> str:
    """Build the new file for `tree` as a temp file next to `file_path`; return its path.

    The source is read for its line ending and, for a .twbx, its other entries. The
    content check runs before the temp file exists. The temp file gets the mode of
    `file_path`. Deletes the temp file itself if building it fails.

    A failed read of the source or write of the temp file raises OSError.

    Returns:
        The path of the temp file, in the folder of `file_path`.

    Raises:
        ToolFailure: If the source archive can't be read, naming it as `given`; or if
            the content check fails, with `content_check_message`, or with the save's
            message when it is None.
    """
    with _reading_archive(given):
        source = _read_twb_bytes(file_path)
    try:
        data = workbook_bytes(tree, source)
    except ToolFailure as e:
        if content_check_message is None:
            raise
        raise ToolFailure(content_check_message) from e

    # In the workbook's folder: os.replace doesn't work across drives or file systems.
    fd, tmp = tempfile.mkstemp(
        dir=os.path.dirname(file_path),
        prefix=f"~{os.path.basename(file_path)}.",
        suffix=".tmp",
    )
    try:
        # Binary mode: fsync on Windows needs a file opened for writing in "wb".
        # The with block closes the file before the replace and before the clean-up,
        # since Windows refuses both on an open file (WinError 32).
        with os.fdopen(fd, "wb") as f:
            if file_path.lower().endswith(".twbx"):
                _write_twbx(file_path, given, data, f)
            else:
                f.write(data)
            f.flush()
            os.fsync(f.fileno())
        shutil.copymode(file_path, tmp)
    except BaseException:
        # Suppressed, so that the original error reaches the caller.
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise
    return tmp


def _parse_file(path: str | Path) -> etree._ElementTree:
    """Parse a .twb or .twbx from disk, without the cache or the project folder check.

    Returns:
        The parsed workbook tree.
    """
    return etree.parse(io.BytesIO(_read_twb_bytes(str(path))), xml_parser())


def find_fingerprints(path: str | Path) -> list[str]:
    """Return the names of the fingerprint attributes and manifest entries in a .twb or .twbx, never the values.

    A file that can't be read raises one of `_UNREADABLE`, ValueError or EOFError.

    Args:
        path: The workbook file; read as given, not through the project folder.

    Returns:
        The names, empty when the workbook holds no fingerprint.
    """
    return fingerprint_names(_parse_file(path).getroot())


def strip_fingerprints(path: str | Path) -> int:
    """Remove the fingerprint from a .twb or .twbx in place, atomically and without a backup.

    A clean file is not written. The rest of the file is written the way a save writes it.
    A file that can't be read raises one of `_UNREADABLE`, ValueError or EOFError; a
    failed write or replace raises OSError.

    Args:
        path: The workbook file; read and written as given, not through the project folder.

    Returns:
        How many attributes and entries were removed, 0 when the file was clean.

    Raises:
        PermissionError: If the file holds a fingerprint and is read-only.
        ToolFailure: If the content check fails, or the file changed on disk between
            the read and the replace; the file is left as it is.
    """
    file_path = str(path)
    # Before the parse, so any change after it shows as a different stamp.
    stamp = _file_stamp(file_path)
    tree = _parse_file(file_path)
    removed = remove_fingerprints(tree.getroot())
    if not removed:
        return 0
    # Checked before the temp file exists: Windows can't delete a read-only temp file
    # (copymode makes it read-only), and on POSIX os.replace would replace a read-only file.
    if not os.access(file_path, os.W_OK):
        raise PermissionError(errno.EACCES, "the file is read-only")
    tmp = _write_temp(file_path, file_path, tree, _STRIP_CONTENT_CHECK_MESSAGE)
    try:
        if _file_stamp(file_path) != stamp:
            raise ToolFailure(
                "the file changed on disk while it was stripped; nothing was written"
            )
        os.replace(tmp, file_path)
    finally:
        # After a successful replace the temp file is already gone.
        with contextlib.suppress(OSError):
            os.remove(tmp)
    return removed


def _save_workbook_to_disk(
    file_path: str, create_backup: bool, given: str
) -> tuple[bool, str | None, int]:
    """Write the cached workbook for `file_path` (a key from `_check_path`) atomically to that file.

    `given` is the path as the caller gave it; a source archive that can no longer be
    read is reported under that name.

    The complete new file is built next to the workbook and then replaces it, so the
    workbook is either the old or the new version. Only a failed disk check drops the
    cached edits; any other failure keeps them, so the save can be repeated. A tree
    unchanged since the read is not written, makes no backup and stays cached.

    The file is written without Tableau's fingerprint. It is removed from a copy, so the
    cached tree keeps it and a failed save leaves the cache as it was.

    Returns:
        (written, backup path, fingerprint entries removed): written is False when the
        cached tree is unchanged since the read; the backup path is None when nothing was
        written or `create_backup` is False; the count is 0 when nothing was written or
        the workbook held no fingerprint.

    Raises:
        ToolFailure: No edits in memory, changed on disk, read-only target, failed content
            check, the .twbx can no longer be read, or reading, writing, the backup or the
            replace failed; the message is the user-facing text.
    """
    tree = context.workbooks.get(file_path)
    if tree is None:
        raise ToolFailure(
            "No modifications found in memory for this workbook. "
            "Use a read or modify tool first, then call save."
        )
    _check_unchanged(file_path)
    # After the disk check, so a file changed on disk is reported even without edits;
    # before the read-only check, so saving an unedited read-only file is no error.
    if _tree_hash(tree) == context.disk_state[file_path][1]:
        return False, None, 0
    # Checked before the temp file exists: Windows can't delete a read-only temp file
    # (copymode makes it read-only), and on POSIX os.replace would replace a read-only file.
    if not os.access(file_path, os.W_OK):
        raise ToolFailure(
            f"'{file_path}' is read-only. Nothing was written and the edits are still "
            "in memory; make the file writable and save again."
        )
    stripped = copy.deepcopy(tree)
    removed = remove_fingerprints(stripped.getroot())
    tmp: str | None = None
    backup: str | None = None
    try:
        # Read after the disk check, so the line ending comes from the file the stamp
        # describes. A content check failure raises before any temp file exists.
        tmp = _write_temp(file_path, given, stripped)
        _check_unchanged(file_path)
        if create_backup:
            backup = _make_backup(file_path)
        os.replace(tmp, file_path)
    except OSError as e:
        # Once the backup exists only the replace is left to fail: the workbook is
        # unchanged, so the backup is not needed.
        if backup is not None:
            with contextlib.suppress(OSError):
                os.remove(backup)
        raise ToolFailure(
            f"Could not write '{file_path}': {e.strerror or e}. The workbook is unchanged "
            "and the edits are still in memory; close any program that has it open and "
            "save again."
        ) from e
    finally:
        # Suppressed, so that the original error reaches the caller; after a
        # successful replace the temp file is already gone.
        if tmp is not None:
            with contextlib.suppress(OSError):
                os.remove(tmp)

    _forget_workbook(file_path)
    return True, backup, removed
