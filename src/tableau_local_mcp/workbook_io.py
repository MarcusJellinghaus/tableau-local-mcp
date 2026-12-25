"""Locate, parse and cache Tableau workbooks (.twb/.twbx)."""

import hashlib
import os
import tempfile
import zipfile

from lxml import etree

from tableau_local_mcp.state import _workbook_cache, _workbook_disk_state


def _resolve_twb_path(filepath: str) -> tuple[str, str | None]:
    """Resolve a .twb or .twbx path to the actual XML file path.

    For .twbx files, extracts the .twb XML to a temp directory.

    Returns:
        (twb_path, twbx_original_path_or_none).

    Raises:
        FileNotFoundError: If the path does not exist.
        ValueError: If a .twbx file contains no .twb file.
    """
    filepath = os.path.expanduser(filepath)
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    if filepath.endswith(".twbx"):
        # Extract the .twb from inside the .twbx zip
        tmpdir = tempfile.mkdtemp(prefix="tableau_mcp_")
        with zipfile.ZipFile(filepath, "r") as z:
            twb_names = [n for n in z.namelist() if n.endswith(".twb")]
            if not twb_names:
                raise ValueError(f"No .twb file found inside {filepath}")
            z.extract(twb_names[0], tmpdir)
            return os.path.join(tmpdir, twb_names[0]), filepath
    return filepath, None


def _mtime_ns(path: str) -> int | None:
    """Return the file's st_mtime_ns, or None if it does not exist."""
    try:
        return os.stat(path).st_mtime_ns
    except FileNotFoundError:
        return None


def _tree_hash(tree: etree._ElementTree) -> bytes:
    """Hash the tree, the same way at parse time and when checking for unsaved edits.

    Returns:
        The SHA-256 digest of the serialized tree.
    """
    return hashlib.sha256(etree.tostring(tree)).digest()


def _forget_workbook(filepath: str) -> None:
    """Drop a workbook from the cache, together with its disk state."""
    _workbook_cache.pop(filepath, None)
    _workbook_disk_state.pop(filepath, None)


def _parse_workbook(filepath: str) -> etree._ElementTree:
    """Parse a TWB file, using cache if available.

    The cached tree is reused while the file's mtime is unchanged, or when it holds
    unsaved edits; otherwise the file is parsed again so external changes are seen.

    Returns:
        The parsed workbook tree, possibly from the cache.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    filepath = os.path.expanduser(filepath)
    mtime = _mtime_ns(filepath)
    if filepath in _workbook_cache:
        cached = _workbook_cache[filepath]
        stored_mtime, stored_hash = _workbook_disk_state[filepath]
        if mtime == stored_mtime or _tree_hash(cached) != stored_hash:
            return cached
        if mtime is None:
            _forget_workbook(filepath)
    if mtime is None:
        raise FileNotFoundError(f"File not found: {filepath}")

    twb_path, _ = _resolve_twb_path(filepath)
    parser = etree.XMLParser(remove_blank_text=False, strip_cdata=False)
    tree = etree.parse(twb_path, parser)
    _workbook_cache[filepath] = tree
    _workbook_disk_state[filepath] = (mtime, _tree_hash(tree))
    return tree
