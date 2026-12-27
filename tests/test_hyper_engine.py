"""Hyper starts (retries, log folder) and the server's temp folder for logs and extracts."""

import asyncio
import atexit
import os
import tempfile
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import (
    Connection,
    Date,
    HyperException,
    Nullability,
    SqlType,
    TableDefinition,
    TableName,
)
from tableauhyperapi.hyperexception import ContextId

from tableau_local_mcp import hyper_engine, state
from tableau_local_mcp.tools.hyper import HyperFileInput, tableau_list_hyper_tables
from tableau_local_mcp.workbook_io import _check_path


class _FlakyHyperProcess:
    """Stands in for HyperProcess: the first `failures` starts raise HyperException."""

    failures = 0
    starts: list[dict[str, str]] = []

    def __init__(self, telemetry: Any, parameters: dict[str, str]) -> None:
        del telemetry  # HyperProcess's signature; unused by the stand-in
        type(self).starts.append(parameters)
        if len(type(self).starts) <= type(self).failures:
            raise HyperException(ContextId(0), f"start {len(type(self).starts)} failed")
        self.parameters = parameters


@pytest.fixture
def flaky(monkeypatch: pytest.MonkeyPatch) -> type[_FlakyHyperProcess]:
    _FlakyHyperProcess.starts = []
    monkeypatch.setattr(hyper_engine, "HyperProcess", _FlakyHyperProcess)
    return _FlakyHyperProcess


def test_start_that_fails_once_is_retried(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = 1

    process = hyper_engine._get_hyper_process({"external_file_blacklist": "*"})

    assert isinstance(process, _FlakyHyperProcess)
    assert len(flaky.starts) == 2
    assert flaky.starts[0] == flaky.starts[1]
    assert process.parameters["external_file_blacklist"] == "*"
    assert "log_dir" in process.parameters


def test_last_failure_is_a_start_failure(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = hyper_engine._HYPER_START_ATTEMPTS

    with pytest.raises(ToolFailure) as raised:
        hyper_engine._get_hyper_process()

    assert len(flaky.starts) == hyper_engine._HYPER_START_ATTEMPTS
    assert str(raised.value).startswith(
        f"Hyper failed to start: start {hyper_engine._HYPER_START_ATTEMPTS} failed"
    ), raised.value
    assert isinstance(raised.value.__cause__, HyperException)


def test_failed_start_does_not_blame_the_file(
    tmp_path: Path, flaky: type[_FlakyHyperProcess]
) -> None:
    """A tool whose Hyper does not start says so, not that the file can't be read."""
    (tmp_path / "data.hyper").write_bytes(b"H")
    flaky.failures = hyper_engine._HYPER_START_ATTEMPTS

    with pytest.raises(ToolFailure) as raised:
        asyncio.run(tableau_list_hyper_tables(HyperFileInput(filepath="data.hyper")))

    message = str(raised.value)
    assert message.startswith("Hyper failed to start: "), message
    assert "could not read" not in message, message


@pytest.fixture
def server_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty folder as the system temp dir, and no server temp folder created yet."""
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    monkeypatch.setattr(hyper_engine, "_temp_dir", None)
    return temp


def _list_tables(path: Path) -> str:
    reply: str = asyncio.run(
        tableau_list_hyper_tables(HyperFileInput(filepath=str(path)))
    )
    return reply


def _extract_of(path: Path) -> Path:
    entries = state.context.hyper_extracts[_check_path(str(path))][2]
    return Path(entries["Data/Extracts/rich.hyper"])


def test_temp_folder_is_deleted_on_exit(
    rich_twbx_path: Path, server_temp: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    callbacks: list[tuple[Callable[..., object], tuple[Any, ...], dict[str, Any]]] = []

    def _register(func: Callable[..., object], *args: Any, **kwargs: Any) -> None:
        callbacks.append((func, args, kwargs))

    monkeypatch.setattr(atexit, "register", _register)

    reply = _list_tables(rich_twbx_path)

    assert "50 rows" in reply
    folders = list(server_temp.iterdir())
    assert len(folders) == 1
    assert (folders[0] / "logs").is_dir()
    assert len(list(folders[0].iterdir())) == 2  # logs and the workbook's folder
    extract = _extract_of(rich_twbx_path)
    assert extract.is_file()
    assert extract.is_relative_to(folders[0])
    assert len(callbacks) == 1

    for func, args, kwargs in callbacks:
        func(*args, **kwargs)

    assert not list(server_temp.iterdir())


def _bump_mtime(path: Path) -> None:
    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 10**9))


def test_replaced_extract_is_deleted(
    rich_twbx_path: Path,
    session_credit_hyper: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
) -> None:
    del server_temp  # used for its setup only
    _list_tables(rich_twbx_path)
    first = _extract_of(rich_twbx_path)

    make_twbx(
        rich_twbx_path,
        {"Data/Extracts/rich.hyper": session_credit_hyper.read_bytes()},
    )
    _bump_mtime(rich_twbx_path)
    _list_tables(rich_twbx_path)
    second = _extract_of(rich_twbx_path)

    assert second != first
    assert not first.exists()
    assert second.is_file()


def test_extracts_of_two_workbooks_get_own_folders(
    tmp_path: Path,
    session_credit_hyper: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
) -> None:
    del server_temp  # used for its setup only
    entries = {"Data/Extracts/rich.hyper": session_credit_hyper.read_bytes()}
    first = make_twbx(tmp_path / "a" / "rich.twbx", entries)
    second = make_twbx(tmp_path / "b" / "rich.twbx", entries)

    first_path, first_entry = hyper_engine._resolve_hyper_path(str(first))
    second_path, _ = hyper_engine._resolve_hyper_path(str(second))
    first_extract, second_extract = Path(first_path), Path(second_path)

    assert first_entry == "Data/Extracts/rich.hyper"
    assert first_extract != second_extract
    assert first_extract.is_file()
    assert second_extract.is_file()


A = "Data/Extracts/a.hyper"
B = "Data/Extracts/b.hyper"

# Orders uses a.hyper (backslash path, nested connection); b.hyper is used by People
# and by a datasource that has only a name.
LABELLED_TWB = r"""<workbook>
  <datasources>
    <datasource caption='Orders' name='federated.orders'>
      <connection class='federated'>
        <named-connections>
          <named-connection name='x'>
            <connection class='hyper' dbname='Data\Extracts\a.hyper' />
          </named-connection>
        </named-connections>
      </connection>
    </datasource>
    <datasource caption='People' name='federated.people'>
      <connection class='hyper' dbname='Data/Extracts/b.hyper' />
    </datasource>
    <datasource name='People copy'>
      <connection class='hyper' dbname='Data/Extracts/b.hyper' />
    </datasource>
  </datasources>
</workbook>
"""


def _entries_of(path: Path) -> dict[str, str]:
    cached = state.context.hyper_extracts.get(_check_path(str(path)))
    return {} if cached is None else cached[2]


def _assert_no_sql_hint_phrases(message: str) -> None:
    """tableau_query_hyper turns these phrases into SQL hints, so engine errors must avoid them."""
    assert "does not exist" not in message
    assert "syntax error" not in message


def test_several_extracts_without_name_list_them_with_captions(
    tmp_path: Path, server_temp: Path, make_twbx: Callable[..., Path]
) -> None:
    del server_temp  # used for its setup only
    path = make_twbx(tmp_path / "two.twbx", {A: b"A", B: b"B"}, twb=LABELLED_TWB)

    with pytest.raises(ToolFailure) as raised:
        hyper_engine._resolve_hyper_path(str(path))

    assert str(raised.value) == (
        "'two.twbx' holds 2 extracts; set extract_name to one of: "
        "'Data/Extracts/a.hyper' (Orders), "
        "'Data/Extracts/b.hyper' (People, People copy)"
    )
    _assert_no_sql_hint_phrases(str(raised.value))
    assert not _entries_of(path)


@pytest.mark.parametrize(("chosen", "other"), [(A, B), (B, A)])
def test_chosen_extract_alone_is_unpacked(
    tmp_path: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
    chosen: str,
    other: str,
) -> None:
    del server_temp  # used for its setup only
    data = {A: b"A", B: b"B"}
    path = make_twbx(tmp_path / "two.twbx", data)

    resolved, entry = hyper_engine._resolve_hyper_path(str(path), chosen)
    hyper_path = Path(resolved)

    assert entry == chosen
    assert hyper_path.read_bytes() == data[chosen]
    entries = _entries_of(path)
    assert other not in entries
    folder = Path(state.context.hyper_extracts[_check_path(str(path))][1])
    files = [p for p in folder.rglob("*") if p.is_file()]
    assert files == [hyper_path]


@pytest.mark.parametrize("entries", [{A: b"A", B: b"B"}, {A: b"A"}])
def test_unknown_name_lists_available_extracts(
    tmp_path: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
    entries: dict[str, bytes],
) -> None:
    del server_temp  # used for its setup only
    path = make_twbx(tmp_path / "wb.twbx", entries, twb=LABELLED_TWB)

    with pytest.raises(ToolFailure) as raised:
        hyper_engine._resolve_hyper_path(str(path), "Data/Extracts/c.hyper")

    labels = {A: "'Data/Extracts/a.hyper' (Orders)"}
    labels[B] = "'Data/Extracts/b.hyper' (People, People copy)"
    assert str(raised.value) == (
        "No extract named 'Data/Extracts/c.hyper' in 'wb.twbx'. Available: "
        + ", ".join(labels[name] for name in entries)
    )
    _assert_no_sql_hint_phrases(str(raised.value))


def test_hyper_file_resolves_to_itself_without_entry(tmp_path: Path) -> None:
    path = tmp_path / "plain.hyper"
    path.write_bytes(b"H")

    assert hyper_engine._resolve_hyper_path("plain.hyper") == (
        _check_path(str(path), hyper_engine._HYPER_TYPES),
        None,
    )


def test_missing_file_is_a_failure_naming_it_as_given() -> None:
    with pytest.raises(ToolFailure, match=r"^File not found: missing\.twbx$"):
        hyper_engine._resolve_hyper_path("missing.twbx")


def test_extract_name_for_hyper_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "plain.hyper"
    path.write_bytes(b"H")

    with pytest.raises(ToolFailure) as raised:
        hyper_engine._resolve_hyper_path(str(path), A)

    assert str(raised.value) == (
        "extract_name applies only to a .twbx; 'plain.hyper' is a .hyper file"
    )
    _assert_no_sql_hint_phrases(str(raised.value))


@pytest.mark.parametrize("twb", ["<workbook", None], ids=["unreadable", "missing"])
def test_no_readable_twb_lists_names_without_captions(
    tmp_path: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
    twb: str | None,
) -> None:
    del server_temp  # used for its setup only
    path = make_twbx(tmp_path / "two.twbx", {A: b"A", B: b"B"}, twb=twb)

    assert hyper_engine._datasource_labels(str(path)) == {}
    with pytest.raises(ToolFailure) as raised:
        hyper_engine._resolve_hyper_path(str(path))

    assert str(raised.value).endswith(
        "set extract_name to one of: 'Data/Extracts/a.hyper', 'Data/Extracts/b.hyper'"
    )


@pytest.mark.parametrize(
    "names", [("../a.hyper", "a.hyper"), ("a.hyper", "A.hyper")], ids=str
)
def test_names_that_clean_to_one_file_stay_apart(
    tmp_path: Path,
    server_temp: Path,
    make_twbx: Callable[..., Path],
    names: tuple[str, str],
) -> None:
    del server_temp  # used for its setup only
    first, second = names
    path = make_twbx(tmp_path / "two.twbx", {first: b"first", second: b"second"})

    first_path = Path(hyper_engine._resolve_hyper_path(str(path), first)[0])
    second_path = Path(hyper_engine._resolve_hyper_path(str(path), second)[0])

    assert first_path != second_path
    assert first_path.read_bytes() == b"first"
    assert second_path.read_bytes() == b"second"


def test_changed_workbook_drops_its_whole_folder(
    tmp_path: Path, server_temp: Path, make_twbx: Callable[..., Path]
) -> None:
    del server_temp  # used for its setup only
    path = make_twbx(tmp_path / "two.twbx", {A: b"A", B: b"B"})
    old_a = Path(hyper_engine._resolve_hyper_path(str(path), A)[0])
    old_b = Path(hyper_engine._resolve_hyper_path(str(path), B)[0])
    old_folder = Path(state.context.hyper_extracts[_check_path(str(path))][1])

    make_twbx(path, {A: b"new A"})
    _bump_mtime(path)
    new_a = Path(hyper_engine._resolve_hyper_path(str(path))[0])

    assert not old_a.exists()
    assert not old_b.exists()
    assert not old_folder.exists()
    assert new_a.read_bytes() == b"new A"


def test_hyper_entry_in_any_letter_case_is_found(
    tmp_path: Path, make_twbx: Callable[..., Path]
) -> None:
    """The entry name comes back as stored, so the unpacking reads the exact archive name."""
    path = make_twbx(tmp_path / "demo.twbx", {"Data/X.HYPER": b"not read"})

    assert hyper_engine._extract_names(str(path)) == ["Data/X.HYPER"]


EXTRACT_TABLE = TableName("Extract", "Extract")


def _read_extract(
    data: bytes, tmp_path: Path
) -> tuple[TableDefinition, list[list[Any]]]:
    """Write the bytes to a .hyper file and read back the table definition and rows."""
    path = tmp_path / "x.hyper"
    path.write_bytes(data)
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path)) as connection,
    ):
        definition = connection.catalog.get_table_definition(EXTRACT_TABLE)
        rows = connection.execute_list_query(
            f"SELECT * FROM {EXTRACT_TABLE}"  # noqa: S608  # TableName escapes the name
        )
    return definition, rows


def test_extract_bytes_hold_typed_nullable_columns_and_rows(tmp_path: Path) -> None:
    names = ["Day", "Name", "Amount"]
    rows: list[tuple[str | float | date | None, ...]] = [
        (date(2024, 1, 31), "Anna", 1.5),
        (None, "Bob", None),
        (date(1999, 12, 1), None, -2.0),
    ]

    data = hyper_engine._extract_bytes(
        "new.twbx", names, ["date", "string", "real"], rows
    )
    definition, back = _read_extract(data, tmp_path)

    columns = definition.columns
    assert [c.name.unescaped for c in columns] == names
    assert [c.type for c in columns] == [
        SqlType.date(),
        SqlType.text(),
        SqlType.double(),
    ]
    assert [c.nullability for c in columns] == [Nullability.NULLABLE] * 3
    assert columns[1].collation == "en_GB"
    assert [
        tuple(v.to_date() if isinstance(v, Date) else v for v in row) for row in back
    ] == rows


def test_extract_bytes_without_rows_hold_an_empty_table(tmp_path: Path) -> None:
    data = hyper_engine._extract_bytes("new.twbx", ["Name"], ["string"], [])

    definition, back = _read_extract(data, tmp_path)

    assert [c.name.unescaped for c in definition.columns] == ["Name"]
    assert back == []


def test_extract_bytes_keep_special_column_names(tmp_path: Path) -> None:
    names = ["Größe €", "Size [cm]", "a,b", "R&D 'x' \"y\""]

    data = hyper_engine._extract_bytes(
        "new.twbx", names, ["string"] * 4, [("1", "2", "3", "4")]
    )
    definition, back = _read_extract(data, tmp_path)

    assert [c.name.unescaped for c in definition.columns] == names
    assert back == [["1", "2", "3", "4"]]


class _FailingInserter:
    """Stands in for Inserter: using it raises HyperException naming the temp folder."""

    def __init__(self, connection: Any, table: Any) -> None:
        del connection, table  # Inserter's signature; unused by the stand-in
        raise HyperException(
            ContextId(0), f"cannot write {hyper_engine._server_temp_dir()}"
        )


def test_failed_extract_build_names_target_only_and_leaves_no_folder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    temp = hyper_engine._server_temp_dir()
    # _get_hyper_process creates `logs` on first use
    before = set(os.listdir(temp)) | {"logs"}
    monkeypatch.setattr(hyper_engine, "Inserter", _FailingInserter)

    with pytest.raises(ToolFailure) as raised:
        hyper_engine._extract_bytes("new.twbx", ["Name"], ["string"], [("a",)])

    message = str(raised.value)
    assert message == "Could not build the extract for 'new.twbx'; nothing was written."
    assert temp not in message
    assert os.path.basename(temp) not in message
    assert set(os.listdir(temp)) <= before
