"""Locate, parse and cache Tableau workbooks (.twb/.twbx)."""

import copy
import hashlib
import os
import tempfile
import zipfile

from lxml import etree
from mcp_coder_utils.fs import normalize_path

from tableau_local_mcp.state import FileStamp, context


def _check_path(filepath: str) -> str:
    """Resolve a path from the caller to its one cache key, inside the project folder.

    Relative paths count from the project folder.

    Returns:
        The str of the resolved path.

    Raises:
        ValueError: If no project folder is set, or the path is refused (outside, `..`,
            a link leading outside); the message names the project folder.
    """
    project_dir = context.project_dir
    if project_dir is None:
        raise ValueError(
            "No project folder is set: start the server with --project-dir <folder>."
        )
    try:
        return str(normalize_path(os.path.expanduser(filepath), project_dir))
    except (ValueError, OSError) as e:
        raise ValueError(
            f"Path '{filepath}' refused: files must lie inside the project folder "
            f"'{project_dir}' (relative paths count from it, no '..'). {e}"
        ) from e


def _twb_entry_name(archive: zipfile.ZipFile) -> str:
    """Return the name of the archive's first .twb entry: the one read and the one a save replaces.

    Raises:
        ValueError: If the archive contains no .twb entry.
    """
    for name in archive.namelist():
        if name.endswith(".twb"):
            return name
    raise ValueError(f"No .twb file found inside {archive.filename}")


def _resolve_twb_path(filepath: str) -> tuple[str, str | None]:
    """Resolve an existing .twb or .twbx path, already checked by `_check_path`, to the XML file path.

    For .twbx files (extension in any letter case), extracts the .twb XML to a temp
    directory; a .twbx without a .twb entry raises ValueError (from `_twb_entry_name`).

    Returns:
        (twb_path, twbx_original_path_or_none).
    """
    if filepath.lower().endswith(".twbx"):
        # Extract the .twb from inside the .twbx zip
        tmpdir = tempfile.mkdtemp(prefix="tableau_mcp_")
        with zipfile.ZipFile(filepath, "r") as z:
            # extract() cleans "..", drive letters and a leading "/" from the entry name,
            # so its returned path stays inside tmpdir; a raw join of the name would not.
            return z.extract(_twb_entry_name(z), tmpdir), filepath
    return filepath, None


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


def _forget_workbook(filepath: str) -> None:
    """Drop a workbook from the cache, together with its disk state."""
    context.workbooks.pop(filepath, None)
    context.disk_state.pop(filepath, None)


def _parse_workbook(filepath: str) -> etree._ElementTree:
    """Parse a TWB file, using cache if available.

    The cached tree is reused while the file's stamp (mtime and size) is unchanged, or
    when it holds unsaved edits; otherwise the file is parsed again so external changes
    are seen.

    Returns:
        The parsed workbook tree, possibly from the cache.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    filepath = _check_path(filepath)
    stamp = _file_stamp(filepath)
    if filepath in context.workbooks:
        cached = context.workbooks[filepath]
        stored_stamp, stored_hash = context.disk_state[filepath]
        if stamp == stored_stamp or _tree_hash(cached) != stored_hash:
            return cached
        if stamp is None:
            _forget_workbook(filepath)
    if stamp is None:
        raise FileNotFoundError(f"File not found: {filepath}")

    twb_path, _ = _resolve_twb_path(filepath)
    parser = etree.XMLParser(
        remove_blank_text=False,
        strip_cdata=False,
        resolve_entities=False,
        no_network=True,
    )
    tree = etree.parse(twb_path, parser)
    context.workbooks[filepath] = tree
    context.disk_state[filepath] = (stamp, _tree_hash(tree))
    return tree


def _store_workbook(filepath: str, tree: etree._ElementTree) -> None:
    """Store a modifying tool's edited copy as the cached workbook, under the cache key of `filepath`."""
    context.workbooks[_check_path(filepath)] = tree


def _parse_workbook_for_edit(filepath: str) -> etree._ElementTree:
    """Return a deep copy of the cached workbook, for a tool that changes it.

    The caller stores the copy with `_store_workbook(path, tree)` only on success, so a call
    that fails or changes nothing leaves the cached workbook as it was.

    Returns:
        An independent copy of the parsed workbook tree.
    """
    return copy.deepcopy(_parse_workbook(filepath))
