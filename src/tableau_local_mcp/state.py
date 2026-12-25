"""The server context: the caches shared by the tools; one instance, cleared in place, never rebound."""

from dataclasses import dataclass, field

from lxml import etree

FileStamp = tuple[int, int]  # (st_mtime_ns, st_size)


@dataclass
class ServerContext:
    """The caches; one instance, `context`."""

    # Parsed workbooks, by cache key
    workbooks: dict[str, etree._ElementTree] = field(default_factory=dict)
    # Stamp of the .twb/.twbx when it was parsed, and sha256 of the parsed tree; same keys as workbooks
    disk_state: dict[str, tuple[FileStamp, bytes]] = field(default_factory=dict)
    # .twbx -> (path of its extracted .hyper, stamp of the .twbx when extracted)
    hyper_extracts: dict[str, tuple[str, FileStamp]] = field(default_factory=dict)

    def clear(self) -> None:
        """Empty all caches in place."""
        self.workbooks.clear()
        self.disk_state.clear()
        self.hyper_extracts.clear()


context = ServerContext()
