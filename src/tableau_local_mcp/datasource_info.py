"""Read what a datasource gets its data from, without secrets or user folders.

Which connection values a reply may show is decided here only: user names are never
shown, and of an absolute path only the file name.
"""

import re

from lxml import etree

# Drive letter, or a leading / or \ (POSIX, UNC and rooted Windows paths).
_ABSOLUTE = re.compile(r"[A-Za-z]:|[/\\]")
# The only list of connection attributes that may hold a path.
_PATH_ATTRS = frozenset({"server", "dbname", "filename"})
_HIDDEN_ATTRS = frozenset({"username"})


def _safe_path(value: str) -> str:
    r"""Return a path as a reply may show it.

    A relative path stays as it is. Of an absolute path (drive letter, leading / or \,
    or a URL with ://) only the part after the last / or \ is kept, so the folders, which
    may name the user, are dropped. The same rule applies on every OS.

    Returns:
        The path, or its file name; "" for an absolute path ending in a slash.
    """
    if _ABSOLUTE.match(value) or "://" in value:
        return re.split(r"[/\\]", value)[-1]
    return value


def _shown_value(attr: str, value: str) -> str:
    """Return what a reply may show of one connection attribute value.

    Returns:
        "" for a hidden attribute (the user name) or a path that cuts to nothing; the
        safe path for a path attribute; else the value unchanged.
    """
    if attr in _HIDDEN_ATTRS:
        return ""
    return _safe_path(value) if attr in _PATH_ATTRS else value


def _real_connections(ds: etree._Element) -> list[etree._Element]:
    """Return the connections a datasource really reads its data from.

    For a federated datasource that is the inner <connection> of every named connection,
    in document order; else the datasource's own <connection>. Only direct children
    count, so the connection of an extract is never the source.

    Returns:
        The connection elements; [] without a connection or for a federated connection
        without named connections.
    """
    conn = ds.find("connection")
    if conn is None:
        return []
    if conn.get("class") != "federated":
        return [conn]
    return list(conn.findall("named-connections/named-connection/connection"))
