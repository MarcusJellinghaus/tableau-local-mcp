"""The FastMCP instance that every tool registers on."""

import logging

from mcp.server.fastmcp import FastMCP

# FastMCP(...) calls logging.basicConfig, which adds a RichHandler to the root logger unless
# the root logger has a handler already. Without this NullHandler every record appears twice
# on stderr, and with --log-file stderr still gets every record.
logging.getLogger().addHandler(logging.NullHandler())

mcp = FastMCP("tableau_local_mcp")
