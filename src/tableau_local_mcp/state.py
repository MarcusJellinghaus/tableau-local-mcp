"""Module-level caches shared by the tools; cleared in place, never rebound."""

from lxml import etree

# In-memory cache of parsed workbooks for multi-step editing workflows
_workbook_cache: dict[str, etree._ElementTree] = {}

# Disk state of each cached workbook when it was parsed: (st_mtime_ns of the
# original .twb/.twbx path, sha256 of the parsed tree). Same keys as _workbook_cache.
_workbook_disk_state: dict[str, tuple[int, bytes]] = {}

# Cache for extracted .hyper file paths from .twbx files
_hyper_extract_cache: dict[str, str] = {}

# st_mtime_ns of each .twbx when its extract in _hyper_extract_cache was taken
_hyper_extract_mtime_cache: dict[str, int] = {}
