"""The server context: the project folder, the SQL switch and the caches shared by the tools; one instance, never rebound."""

from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

FileStamp = tuple[int, int]  # (st_mtime_ns, st_size)


@dataclass
class ServerContext:
    """The project folder and the caches; one instance, `context`."""

    project_dir: Path | None = (
        None  # the folder every file must lie in; set once by main()
    )
    allow_sql_queries: bool = (
        False  # True once enable_query_tool() registered tableau_query_hyper
    )
    # Parsed workbooks, by cache key
    workbooks: dict[str, etree._ElementTree] = field(default_factory=dict)
    # Stamp of the .twb/.twbx when it was parsed, and sha256 of the parsed tree; same keys as workbooks
    disk_state: dict[str, tuple[FileStamp, bytes]] = field(default_factory=dict)
    # .twbx -> (its stamp when unpacked, its extract folder, {.hyper entry name: unpacked path})
    hyper_extracts: dict[str, tuple[FileStamp, str, dict[str, str]]] = field(
        default_factory=dict
    )

    def clear(self) -> None:
        """Empty all caches in place; project_dir and allow_sql_queries are kept."""
        self.workbooks.clear()
        self.disk_state.clear()
        self.hyper_extracts.clear()


context = ServerContext()
