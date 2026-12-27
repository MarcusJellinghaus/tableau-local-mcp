"""Run a command, or start the MCP server over stdio: `python -m tableau_local_mcp`."""

import importlib
import sys

# Command name -> the module whose run(argv) -> int carries it out. A command is
# imported only when it is called, and the server only in server mode.
_COMMANDS = {
    "check": "tableau_local_mcp.checks.command",
    "describe": "tableau_local_mcp.describe.command",
    "fingerprint": "tableau_local_mcp.fingerprint_command",
}


def main(argv: list[str] | None = None) -> None:
    """Run the command named first in argv, or else the server with argv as its options."""
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in _COMMANDS:
        command = importlib.import_module(_COMMANDS[args[0]])
        sys.exit(command.run(args[1:]))
    from tableau_local_mcp import server  # pylint: disable=import-outside-toplevel

    server.main(args)


if __name__ == "__main__":
    main()
