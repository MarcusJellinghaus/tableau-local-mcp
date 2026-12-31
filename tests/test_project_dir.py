"""Every tool opens and writes only files inside the project folder, one cache entry per file."""

import asyncio
import importlib
import inspect
import json
import os
import pkgutil
import re
import sys
import tempfile
import zipfile
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any, get_type_hints

import pytest
from conftest import MINIMAL_TWB
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel

import tableau_local_mcp.tools
from tableau_local_mcp import app, server, state  # noqa: F401
from tableau_local_mcp.hyper_engine import _resolve_hyper_path
from tableau_local_mcp.tools import calc_fields, hyper, workbook
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

Tool = Callable[[Any], Coroutine[Any, Any, str]]

# Real inputs for tools that answer before touching the path.
EXTRA_ARGS: dict[str, dict[str, Any]] = {
    "tableau_add_totals": {"worksheet_name": "Sheet 1", "row_totals": True},
    "tableau_set_axis": {"worksheet_name": "Sheet 1", "title": "T"},
    "tableau_set_worksheet_format": {"worksheet_name": "Sheet 1", "font_size": "10"},
    "tableau_modify_worksheet": {"worksheet_name": "Sheet 1", "title": "T"},
    "tableau_modify_dashboard": {"dashboard_name": "Dash", "title": "T"},
    "tableau_modify_shelves": {"worksheet_name": "Sheet 1", "swap": True},
    "tableau_query_hyper": {"sql": "SELECT 1"},
    "tableau_add_encoding": {"encoding_type": "color"},
    "tableau_remove_encoding": {"encoding_type": "color"},
    "tableau_set_legend": {"legend_type": "color"},
    "tableau_set_tooltip": {"tooltip_lines": [{"segments": [{"text": "T"}]}]},
    "tableau_modify_set": {"set_name": "S", "add_members": ["East"]},
    "tableau_set_color_palette": {"mark_color": "#FF0000"},
    "tableau_add_calculated_field": {"formula": "1"},
    "tableau_modify_calculated_field": {"new_formula": "1"},
    "tableau_add_group": {"groups": {}},
    "tableau_add_bin": {"bin_size": 10},
    "tableau_create_workbook": {"csv_path": "missing.csv"},
}


@pytest.fixture
def outside_twb(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A workbook outside the project folder."""
    path = tmp_path_factory.mktemp("outside") / "outside.twb"
    path.write_text(MINIMAL_TWB, encoding="utf-8")
    return path


def _link(link: Path, target: Path) -> Path:
    """Create a symlink, or skip the test where links can't be created."""
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f"cannot create a symlink here: {e}")
    return link


def _assert_refused(reply: str, path: str, reason: str) -> None:
    """The refusal names the path, the reason and the project folder once each."""
    assert f"Path '{path}' refused: {reason}. " in reply, reply
    assert reply.count(path) == 1, reply
    assert reply.count(str(state.context.project_dir)) == 1, reply


def _list_fields(path: str) -> str:
    reply: str = asyncio.run(
        workbook.tableau_list_fields(workbook.ListFieldsInput(filepath=path))
    )
    return reply


def _save(path: str) -> str:
    reply: str = asyncio.run(
        workbook.tableau_save_workbook(workbook.SaveWorkbookInput(filepath=path))
    )
    return reply


def _query(path: str) -> str:
    reply: str = asyncio.run(
        hyper.tableau_query_hyper(hyper.HyperQueryInput(filepath=path, sql="SELECT 1"))
    )
    return reply


# (call, kind of file)
TOOLS = [
    pytest.param(_list_fields, "twb", id="list_fields"),
    pytest.param(_save, "twb", id="save_workbook"),
    pytest.param(_query, "hyper", id="query_hyper"),
]


@pytest.mark.parametrize(("call", "kind"), TOOLS)
@pytest.mark.parametrize("which", ["absolute", "dotdot", "link", "nul"])
def test_refusals(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    call: Callable[[str], str],
    kind: str,
    which: str,
) -> None:
    """An outside path, a `..` path, a link leading outside and a NUL path are refused with their reason."""
    outside: Path = (
        request.getfixturevalue("outside_twb")
        if kind == "twb"
        else request.getfixturevalue("session_credit_hyper")
    )
    ext = ".twb" if kind == "twb" else ".hyper"
    outside_reason = "it lies outside, or a link leads outside"
    if which == "absolute":
        path, reason = str(outside), outside_reason
    elif which == "dotdot":
        path = "sub/../sales.twb" if kind == "twb" else "sub/../credit.hyper"
        reason = "'..' is not allowed"
    elif which == "link":
        _link(tmp_path / f"link{ext}", outside)
        path, reason = f"link{ext}", outside_reason
    else:
        path, reason = f"bad\0{ext}", "it can't be resolved"

    with pytest.raises(ToolFailure) as info:
        call(path)
    _assert_refused(str(info.value), path, reason)


def test_one_cache_entry_per_file(twb_path: Path) -> None:
    for spelling in ("sales.twb", "./sales.twb", str(twb_path)):
        assert "Amount" in _list_fields(spelling)

    assert len(state.context.workbooks) == 1
    assert _check_path(str(twb_path)) in state.context.workbooks


@pytest.mark.skipif(sys.platform != "win32", reason="letter case matters on Windows")
def test_windows_letter_case(tmp_path: Path) -> None:
    """A .twbx stored as `.TWBX` is read, changed and saved under a lowercase spelling."""
    with zipfile.ZipFile(tmp_path / "Sales.TWBX", "w") as archive:
        archive.writestr("sales.twb", MINIMAL_TWB)
    path = str(tmp_path / "Sales.twbx")

    assert "Amount" in _list_fields(path)
    asyncio.run(
        calc_fields.tableau_add_calculated_field(
            calc_fields.AddCalculatedFieldInput(
                filepath=path, field_name="Double", formula="[Amount] * 2"
            )
        )
    )

    reply = _save(path)
    assert reply.startswith("Workbook saved"), reply
    assert zipfile.is_zipfile(tmp_path / "Sales.TWBX")
    with zipfile.ZipFile(tmp_path / "Sales.TWBX") as archive:
        root = etree.fromstring(archive.read("sales.twb"))
    assert [c.get("formula") for c in root.iter("calculation")] == ["[Amount] * 2"]


def test_no_project_folder(twb_path: Path) -> None:
    state.context.project_dir = None

    with pytest.raises(ToolFailure, match="--project-dir"):
        _list_fields(str(twb_path))


def _filepath_tools() -> list[tuple[str, str, Tool, type[BaseModel]]]:
    """(module name, tool name, tool, params model) of every tool whose input has `filepath`."""
    found = []
    for info in pkgutil.iter_modules(tableau_local_mcp.tools.__path__):
        module = importlib.import_module(f"tableau_local_mcp.tools.{info.name}")
        for name, fn in inspect.getmembers(module, inspect.iscoroutinefunction):
            if not name.startswith("tableau_") or fn.__module__ != module.__name__:
                continue
            model = get_type_hints(fn).get("params")
            if (
                isinstance(model, type)
                and issubclass(model, BaseModel)
                and "filepath" in model.model_fields
            ):
                found.append((info.name, name, fn, model))
    return found


def test_all_tools_with_a_filepath_refuse_outside_paths(
    outside_twb: Path, session_credit_hyper: Path
) -> None:
    hyper.enable_query_tool()
    tools = _filepath_tools()
    registered = asyncio.run(app.mcp.list_tools())
    assert len(tools) == sum(
        '"filepath"' in json.dumps(tool.inputSchema) for tool in registered
    )
    project_dir = re.escape(str(state.context.project_dir))

    for module_name, name, fn, model in tools:
        outside = session_credit_hyper if module_name == "hyper" else outside_twb
        params = model.model_construct(
            filepath=str(outside), **EXTRA_ARGS.get(name, {})
        )
        with pytest.raises(ToolFailure, match=project_dir):
            asyncio.run(fn(params))


def test_no_input_model_validates_filepath() -> None:
    """The file type is checked once, in `_check_path`, not by a validator of the input."""
    for _, name, _, model in _filepath_tools():
        for decorator in model.__pydantic_decorators__.field_validators.values():
            assert "filepath" not in decorator.info.fields, name


BACKUP = "demo.twbx.20261224_190500.bak"


@pytest.mark.parametrize(
    "case", ["existing_csv", "missing_csv", "outside_csv", "upper_twbx", "backup"]
)
def test_all_tools_with_a_filepath_check_the_file_type(
    tmp_path: Path, tmp_path_factory: pytest.TempPathFactory, case: str
) -> None:
    """Path first, then type, then existence: in every tool, with one message per case."""
    hyper.enable_query_tool()
    (tmp_path / "demo.csv").write_text("a,b", encoding="utf-8")
    (tmp_path / BACKUP).write_bytes(b"backup")
    outside_csv = tmp_path_factory.mktemp("outside") / "outside.csv"
    outside_csv.write_text("a,b", encoding="utf-8")
    filepath = {
        "existing_csv": "demo.csv",
        "missing_csv": "missing.csv",
        "outside_csv": str(outside_csv),
        "upper_twbx": "missing.TWBX",
        "backup": BACKUP,
    }[case]

    for module_name, name, fn, model in _filepath_tools():
        if module_name == "hyper":
            noun, types = "an extract", ".hyper or .twbx"
        elif name == "tableau_create_workbook":
            noun, types = "a workbook", ".twbx"
        else:
            noun, types = "a workbook", ".twb or .twbx"
        params = model.model_construct(filepath=filepath, **EXTRA_ARGS.get(name, {}))
        with pytest.raises(ToolFailure) as info:
            asyncio.run(fn(params))
        message = str(info.value)

        if case in ("existing_csv", "missing_csv"):
            expected = f"'{filepath}' is not {noun}: a {types} file is needed"
            assert message == expected, name
        elif case == "outside_csv":
            assert "refused" in message, name
            assert str(state.context.project_dir) in message, name
        elif case == "upper_twbx":
            assert "is not a" not in message, (name, message)
            assert "is a backup" not in message, (name, message)
        else:
            assert message == (
                f"'{BACKUP}' is a backup: copy it to a new name with its original "
                "extension (.twb or .twbx) first"
            ), name


def _crafted_archive(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    which: str,
    content: bytes,
) -> tuple[Path, Path]:
    """A .twbx whose only .hyper entry has a crafted name, and a decoy where a raw join would land.

    Returns:
        (archive, extract folder that the patched `tempfile.mkdtemp` hands out).
    """
    extract = tmp_path / "a" / "b" / "extract"
    extract.mkdir(parents=True)
    monkeypatch.setattr(tempfile, "mkdtemp", lambda *args, **kwargs: str(extract))
    decoy = tmp_path / "a" / "decoy.hyper"
    decoy.write_bytes(b"decoy")
    entry = "../../decoy.hyper" if which == "dotdot" else decoy.as_posix()
    archive = tmp_path / "crafted.twbx"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(entry, content)
    return archive, extract


def test_reading_twbx_leaves_no_temp_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, twbx_path: Path
) -> None:
    """The .twb of a .twbx is read from the zip in memory, so nothing lands in the temp folder."""
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))

    reply = _list_fields(str(twbx_path))

    assert "Amount" in reply, reply
    assert not list(temp.iterdir())


@pytest.mark.parametrize("which", ["dotdot", "absolute"])
def test_resolve_hyper_path_keeps_crafted_entry_inside(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    session_credit_hyper: Path,
    which: str,
) -> None:
    content = session_credit_hyper.read_bytes()
    archive, extract = _crafted_archive(tmp_path, monkeypatch, which, content)

    with zipfile.ZipFile(archive) as z:
        crafted = z.namelist()[0]

    hyper_path, entry = _resolve_hyper_path(str(archive))

    assert entry == crafted
    assert Path(hyper_path).resolve().is_relative_to(extract.resolve())
    assert Path(hyper_path).read_bytes() == content


def test_parser_does_not_expand_entities(tmp_path: Path) -> None:
    """Internal entities stay unexpanded: lxml would resolve them by default."""
    declaration, rest = MINIMAL_TWB.split("\n", 1)
    rest = rest.replace(
        "<workbook version='18.1'>",
        "<workbook version='18.1'>\n  <note>&secret;</note>",
    )
    text = f'{declaration}\n<!DOCTYPE workbook [<!ENTITY secret "EXPANDED">]>\n{rest}'
    path = tmp_path / "entities.twb"
    path.write_text(text, encoding="utf-8")

    tree = _parse_workbook(str(path))

    assert "EXPANDED" not in "".join(str(t) for t in tree.getroot().itertext())
