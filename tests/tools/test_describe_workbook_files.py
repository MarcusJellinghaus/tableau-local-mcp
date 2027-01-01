"""describe_workbook without a name: the line naming the files of a .twbx."""

from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    describe_workbook,
)


def _head(run_tool: Callable[..., str], path: Path) -> list[str]:
    """The overview's lines up to the first blank one."""
    reply = run_tool(describe_workbook, DescribeWorkbookInput, file_path=str(path))
    return reply.split("\n\n")[0].splitlines()


def test_a_twbx_lists_every_file_with_its_size(
    tmp_path: Path,
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    twb = "<workbook version='18.1' />"
    path = make_twbx(
        tmp_path / "sales.twbx",
        {"Data/": b"", "Image/logo.txt": b"keep me", "Data/big, one.csv": b"x" * 1234},
        twb=twb,
    )

    head = _head(run_tool, path)

    assert head[-1] == (
        f"Files in the .twbx: sales.twb ({len(twb)} bytes), "
        'Image/logo.txt (7 bytes), "Data/big, one.csv" (1,234 bytes)'
    ), head


def test_a_twb_has_no_files_line(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    head = _head(run_tool, write_twb("<workbook version='18.1' />"))

    assert not any("Files in" in line for line in head), head


def test_the_files_line_names_twenty_files_and_counts_the_rest(
    tmp_path: Path,
    make_twbx: Callable[..., Path],
    run_tool: Callable[..., str],
) -> None:
    entries = {f"Image/{i:02d}.png": b"x" for i in range(21)}
    path = make_twbx(tmp_path / "many.twbx", entries)

    line = _head(run_tool, path)[-1]

    assert line.count(" bytes)") == 20, line
    assert line.endswith("Image/18.png (1 bytes), and 2 more"), line
