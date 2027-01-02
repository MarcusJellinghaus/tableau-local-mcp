"""Helpers of the tests for errors that name a next step."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]


def refused(message: str) -> pytest.RaisesExc[ToolFailure]:
    """Expect a ToolFailure whose whole message is ``message``.

    Returns:
        The ``pytest.raises`` context.
    """
    return pytest.raises(ToolFailure, match=f"^{re.escape(message)}$")
