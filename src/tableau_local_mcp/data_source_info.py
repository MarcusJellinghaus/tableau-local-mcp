"""Read what a datasource gets its data from, without secrets or user folders.

Which connection values a reply may show is decided here only: user names are never
shown, nor a value that embeds a password, user name or access token (hidden when in
doubt); of an absolute path only the file name.
"""

import re
from dataclasses import dataclass, replace

from lxml import etree

# Drive letter, or a leading / or \ (POSIX, UNC and rooted Windows paths).
_ABSOLUTE = re.compile(r"[A-Za-z]:|[/\\]")
# The only list of connection attributes that may hold a path.
_PATH_ATTRS = frozenset({"server", "dbname", "filename"})
_HIDDEN_ATTRS = frozenset({"username"})
# The only connection attributes a reply may show, in the order of ConnectionInfo's fields
_CONNECTION_ATTRS = (
    "class",
    "filename",
    "server",
    "port",
    "dbname",
    "server-ds-friendly-name",
)
# A secret or user key followed by "=": hides the whole value. A secret key also counts
# at the end of a longer key ("ClientSecret", "AccessToken"); the short user keys and
# "sig" only as a whole key, so "design=2.csv" and "guid=1.csv" stay shown.
_SECRET_KEY = re.compile(
    r"(?:password|passwd|pwd|token|secret|apikey|accountkey"
    r"|(?<![a-z0-9])(?:user(?: ?name| ?id|_id)?|uid|sig))\s*=",
    re.IGNORECASE,
)
# Hidden on "@" only with a ":" before it (outside a drive path); all others on any "@".
_AT_NEEDS_COLON = frozenset({"filename", "caption"})
_DRIVE_PATH = re.compile(r"[A-Za-z]:[/\\]")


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

    The checks run on the complete raw value, before the folder cut. A value that may
    embed a password, user name or token is hidden when in doubt: a secret or user key
    followed by "=", a URL with both a query and an "@", or an "@" outside a URL. A
    file name or caption is hidden on an "@" only with a ":" before it, and not in a
    drive path, so "report@2024.csv" stays shown. Of any other URL the query and
    everything up to the last "@" are dropped.

    Returns:
        "" for a hidden attribute (the user name), a value that may embed a secret or
        a path that cuts to nothing; the safe path for a path attribute; else the
        value unchanged.
    """
    if attr in _HIDDEN_ATTRS or _SECRET_KEY.search(value):
        return ""
    if "://" in value:
        if "?" in value and "@" in value:
            return ""
        rest = value.split("?")[0].rsplit("@", 1)[-1]
        return re.split(r"[/\\]", rest)[-1] if attr in _PATH_ATTRS else rest
    before_at, at, _ = value.rpartition("@")
    if at and (
        attr not in _AT_NEEDS_COLON
        or (":" in before_at and not _DRIVE_PATH.match(value))
    ):
        return ""
    return _safe_path(value) if attr in _PATH_ATTRS else value


def _shown_link(link: str) -> str:
    """Return what a description may show of a web zone, image zone or URL action link.

    A link that can hold a secret, a secret or user key in its query or an ``@``
    anywhere, is hidden. An http(s) link is shown in full, so a design change such as
    ``?region=<Region>`` stays visible; any other link is a path and goes through
    ``_safe_path``.

    Returns:
        "" for a link that may hold a secret; the http(s) link unchanged; else the
        path as ``_safe_path`` shows it.
    """
    if "@" in link or _SECRET_KEY.search(link.partition("?")[2]):
        return ""
    if re.match(r"https?://", link, re.IGNORECASE):
        return link
    return _safe_path(link)


def _connection_label(named: etree._Element) -> str:
    """Return how a reply may name a <named-connection>: its caption, else its name.

    Returns:
        The caption as _shown_value shows it; the name when that is ""; "" when there
        is neither.
    """
    return _shown_value("caption", named.get("caption", "")) or named.get("name", "")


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


@dataclass(frozen=True)
class ConnectionInfo:
    """Allow-listed attributes of one real connection, as _shown_value lets a reply show them."""

    cls: str
    filename: str = ""
    server: str = ""
    port: str = ""
    dbname: str = ""
    friendly_name: str = ""  # server-ds-friendly-name
    site: str = ""  # <repository-location site> of the datasource

    @property
    def kind(self) -> str:
        """Where the data comes from: "published", "file", "database" or "other"."""
        if self.cls == "sqlproxy":
            return "published"
        if self.filename:
            return "file"
        if self.server or self.dbname:
            return "database"
        return "other"


@dataclass(frozen=True)
class DataSourceInfo:
    """What a datasource reads its data from, and how many calculated fields it holds."""

    name: str
    caption: str
    connections: tuple[ConnectionInfo, ...]
    extract: bool | None  # None: no <extract>; False: switched off
    calculated_fields: int


def _shown_attr(conn: etree._Element, attr: str) -> str:
    """Return one attribute of a connection as _shown_value lets a reply show it.

    Returns:
        The shown value; "" when the attribute is missing.
    """
    return _shown_value(attr, conn.get(attr, ""))


def _read_datasource(ds: etree._Element) -> DataSourceInfo:
    """Read a top-level <datasource>; connection values only as _shown_value shows them.

    Returns:
        The datasource's name, caption, real connections, extract state and the number
        of its own columns that hold a calculation.
    """
    repo = ds.find("repository-location")
    site = _shown_value("site", repo.get("site", "")) if repo is not None else ""
    connections = tuple(
        replace(
            ConnectionInfo(*(_shown_attr(conn, attr) for attr in _CONNECTION_ATTRS)),
            site=site,
        )
        for conn in _real_connections(ds)
    )
    ext = ds.find("extract")
    extract = (
        None
        if ext is None
        else ext.get("enabled", "true").lower() not in ("false", "0")
    )
    calculated = sum(
        1
        for col in ds.findall("column")
        if col.find("calculation") is not None or col.get("calculation") is not None
    )
    return DataSourceInfo(
        name=ds.get("name", ""),
        caption=ds.get("caption", ""),
        connections=connections,
        extract=extract,
        calculated_fields=calculated,
    )
