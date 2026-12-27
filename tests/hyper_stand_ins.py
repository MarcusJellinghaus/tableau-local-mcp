"""Stand-ins for Hyper API classes, shared by the tests that make Hyper fail."""

from typing import Any

from tableauhyperapi import HyperException
from tableauhyperapi.hyperexception import ContextId

from tableau_local_mcp import hyper_engine


class FailingInserter:
    """Stands in for Inserter: using it raises HyperException naming the temp folder."""

    def __init__(self, connection: Any, table: Any) -> None:
        del connection, table  # Inserter's signature; unused by the stand-in
        raise HyperException(
            ContextId(0), f"cannot write {hyper_engine._server_temp_dir()}"
        )
