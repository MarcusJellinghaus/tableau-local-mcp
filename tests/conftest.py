"""Shared fixtures: minimal workbooks, built per test because *.twb(x) is gitignored.

The exception is the dummy-data samples under tests/sample_workbooks/.
"""

import asyncio
import contextlib
import importlib
import inspect
import logging
import pkgutil
import zipfile
from collections.abc import Callable, Coroutine, Iterator, Sequence
from functools import cache
from pathlib import Path
from typing import Any

import pytest
from check_samples import (
    ACTIONS,
    DASHBOARD,
    DASHBOARD_WINDOW,
    FILTER,
    PARAMETERS,
    Damage,
    replace_once,
    sample_xml,
    write_sample,
)
from lxml import etree
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import BaseModel
from tableauhyperapi import Connection, CreateMode, Name, TableName

import tableau_local_mcp
import tableau_local_mcp.tools
from tableau_local_mcp import app, hyper_engine, state
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

MINIMAL_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


# A 26.x workbook the schema accepts once a worksheet (and its window) is created.
SCHEMA_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='{version}' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='{version}' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource caption='Sales' inline='true' name='federated.sales' version='{version}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets />
  <windows />
</workbook>
"""


RICH_TWB = MINIMAL_TWB.replace(
    "<worksheets />",
    "<worksheets>\n    <worksheet name='Sheet 1'>\n      <table />\n    </worksheet>\n  </worksheets>",
)


SCHEMAS_DIR = Path(tableau_local_mcp.__file__).parent / "schemas"

# Workbook version -> Tableau's XSD
SCHEMA_FILES = {
    "18.1": "twb_2026.3.0.xsd",  # the schema the checker uses for 18.1 too
    "26.1": "twb_2026.1.0.xsd",
    "26.2": "twb_2026.2.0.xsd",
    "26.3": "twb_2026.3.0.xsd",
}


@cache
def _load_schema(version: str) -> etree.XMLSchema:
    """Load Tableau's XSD, pointing its two imports without a location to our stand-ins."""
    xsd = etree.parse(str(SCHEMAS_DIR / "tableau" / SCHEMA_FILES[version]))
    stand_ins = {
        "http://www.tableausoftware.com/xml/user": "user.xsd",
        "http://www.w3.org/XML/1998/namespace": "xml.xsd",
    }
    for element in xsd.getroot().findall("{http://www.w3.org/2001/XMLSchema}import"):
        stand_in = SCHEMAS_DIR / stand_ins[element.get("namespace", "")]
        element.set("schemaLocation", stand_in.as_uri())
    return etree.XMLSchema(xsd)


@pytest.fixture
def modifying_tools() -> dict[str, Callable[..., Any]]:
    """Every coroutine in tableau_local_mcp.tools whose source calls _store_workbook(, by name."""
    tools: dict[str, Callable[..., Any]] = {}
    for info in pkgutil.iter_modules(tableau_local_mcp.tools.__path__):
        module = importlib.import_module(f"tableau_local_mcp.tools.{info.name}")
        for name, fn in inspect.getmembers(module, inspect.iscoroutinefunction):
            if "_store_workbook(" in inspect.getsource(fn):
                tools[name] = fn
    return tools


@pytest.fixture
def schema_errors() -> Callable[[Path], list[str]]:
    """Validate the cached (unsaved) workbook against the XSD of its version."""

    def _errors(path: Path) -> list[str]:
        # Parse again: line numbers then refer to the XML as it would be saved.
        root = etree.fromstring(
            etree.tostring(state.context.workbooks[_check_path(str(path))])
        )
        schema = _load_schema(root.get("version", ""))
        schema.validate(root)
        error_log: Any = schema.error_log  # lxml-stubs doesn't know it is iterable
        return [f"line {error.line}: {error.message}" for error in error_log]

    return _errors


def _write_credit_hyper(path: Path) -> None:
    """Write a .hyper with table "public"."t" whose column "Credit Limit" holds 1 to 50."""
    with (
        hyper_engine._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.execute_command('CREATE TABLE "public"."t" ("Credit Limit" INTEGER)')
        connection.execute_command(
            'INSERT INTO "public"."t" SELECT generate_series(1, 50)'
        )


@pytest.fixture(autouse=True)
def fresh_context(tmp_path: Path) -> Iterator[None]:
    """Empty the shared context's caches, make tmp_path the project folder and turn SQL off.

    A test that called enable_query_tool() gets tableau_query_hyper removed again afterwards.
    """
    state.context.clear()
    state.context.project_dir = tmp_path.resolve()
    state.context.allow_sql_queries = False
    yield
    state.context.clear()
    state.context.project_dir = None
    state.context.allow_sql_queries = False
    with contextlib.suppress(ToolError):
        app.mcp.remove_tool("tableau_query_hyper")


@pytest.fixture(autouse=True)
def reset_logging() -> Iterator[None]:
    """Remove the handlers setup_logging added and restore the root level after each test.

    Without this, a main() test leaves a stderr handler bound to pytest's closed capture
    stream behind. The exact-type check spares pytest's LogCaptureHandler (a StreamHandler
    subclass), which a snapshot taken at setup would not know about.
    """
    root = logging.getLogger()
    level = root.level
    yield
    for handler in root.handlers[:]:
        if type(handler) in (logging.StreamHandler, logging.FileHandler):
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level)


@pytest.fixture
def twb_path(tmp_path: Path) -> Path:
    """A minimal .twb with one datasource and two fields."""
    path = tmp_path / "sales.twb"
    path.write_text(MINIMAL_TWB, encoding="utf-8")
    return path


@pytest.fixture
def sheet_workbook(tmp_path: Path) -> Callable[..., Path]:
    """Factory: write a 26.x workbook and add worksheet "Sheet 1" with the given rows and cols."""

    def _make(rows: list[str], cols: list[str], version: str = "26.3") -> Path:
        path = tmp_path / "sales.twb"
        path.write_text(SCHEMA_TWB.format(version=version), encoding="utf-8")
        params = CreateWorksheetInput.model_validate(
            {
                "filepath": str(path),
                "worksheet_name": "Sheet 1",
                "rows": rows,
                "cols": cols,
            }
        )
        reply = asyncio.run(tableau_create_worksheet(params))
        assert "Created worksheet" in reply
        return path

    return _make


@pytest.fixture
def write_twb(tmp_path: Path) -> Callable[[str], Path]:
    """Write a workbook XML string to tmp_path / "wb.twb" and return the path."""

    def _write(xml: str) -> Path:
        path = tmp_path / "wb.twb"
        path.write_text(xml, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def run_tool() -> Callable[..., str]:
    """Run an async tool: run_tool(tool, model, **fields) -> the tool's reply."""

    def _run(
        tool: Callable[[Any], Coroutine[Any, Any, str]],
        model: type[BaseModel],
        **fields: Any,
    ) -> str:
        return asyncio.run(tool(model.model_validate(fields)))

    return _run


@pytest.fixture
def twbx_path(tmp_path: Path) -> Path:
    """A minimal .twbx: the .twb plus one other archive entry."""
    path = tmp_path / "sales.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("sales.twb", MINIMAL_TWB)
        archive.writestr("Image/logo.txt", "keep me")
    return path


@pytest.fixture
def make_twbx() -> Callable[..., Path]:
    """Factory: make_twbx(path, entries, twb="<workbook />") writes a .twbx and returns its path.

    The zip holds `<stem>.twb` with `twb` (no .twb entry when `twb` is None), then
    `entries` (name -> bytes) in order.
    """

    def _make(
        path: Path, entries: dict[str, bytes], twb: str | None = "<workbook />"
    ) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as archive:
            if twb is not None:
                archive.writestr(f"{path.stem}.twb", twb)
            for name, data in entries.items():
                archive.writestr(name, data)
        return path

    return _make


@pytest.fixture
def make_hyper(tmp_path: Path) -> Callable[..., Path]:
    """Factory: make_hyper(name, table, column, values) writes tmp_path / "hypers" / name.

    The file holds the table "Extract".<table> with one INTEGER column `column` holding
    `values`; with `table` None it holds no table.
    """

    def _make(
        name: str,
        table: str | None,
        column: str = "Value",
        values: Sequence[int] = (),
    ) -> Path:
        path = tmp_path / "hypers" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with (
            hyper_engine._get_hyper_process() as hyper,
            Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
        ):
            if table is not None:
                target = TableName("Extract", table)
                connection.execute_command('CREATE SCHEMA "Extract"')
                connection.execute_command(
                    f"CREATE TABLE {target} ({Name(column)} INTEGER)"
                )
                if values:
                    rows = ", ".join(f"({int(v)})" for v in values)
                    connection.execute_command(
                        f"INSERT INTO {target} VALUES {rows}"  # noqa: S608  # TableName escapes the name
                    )
        return path

    return _make


@pytest.fixture
def credit_limit_hyper(tmp_path: Path) -> Path:
    """A .hyper with table "public"."t" whose column "Credit Limit" holds 1 to 50."""
    path = tmp_path / "credit.hyper"
    _write_credit_hyper(path)
    return path


@pytest.fixture(scope="session")
def session_credit_hyper(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Built once per session; tests must not modify it, only zip it into their own .twbx."""
    path = tmp_path_factory.mktemp("hyper") / "credit.hyper"
    _write_credit_hyper(path)
    return path


@pytest.fixture
def rich_twb_path(tmp_path: Path) -> Path:
    """A .twb like MINIMAL_TWB plus one worksheet "Sheet 1" with an empty table."""
    path = tmp_path / "rich.twb"
    path.write_text(RICH_TWB, encoding="utf-8")
    return path


@pytest.fixture
def rich_twbx_path(tmp_path: Path, session_credit_hyper: Path) -> Path:
    """tmp_path / "rich.twbx": entry "rich.twb" (RICH_TWB) + "Data/Extracts/rich.hyper"."""
    path = tmp_path / "rich.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("rich.twb", RICH_TWB)
        archive.write(session_credit_hyper, "Data/Extracts/rich.hyper")
    return path


@pytest.fixture
def damage(tmp_path: Path) -> Damage:
    """Write tmp_path / "copy.twbx": the sample with (old, new) replacements in its XML."""

    def _damage(*replacements: tuple[str, str]) -> Path:
        xml = sample_xml()
        for old, new in replacements:
            xml = replace_once(xml, old, new)
        return write_sample(tmp_path / "copy.twbx", xml)

    return _damage


@pytest.fixture
def damage_rich(damage: Damage) -> Damage:
    """Like damage, on a sample with a parameter, filter, dashboard and actions."""

    def _damage(*replacements: tuple[str, str]) -> Path:
        return damage(
            ("<datasources>", f"<datasources>{PARAMETERS}"),
            ("</datasources>", f"</datasources>{ACTIONS}"),
            ("</datasource-dependencies>", f"</datasource-dependencies>{FILTER}"),
            ("</worksheets>", f"</worksheets>{DASHBOARD}"),
            ("</windows>", f"{DASHBOARD_WINDOW}</windows>"),
            *replacements,
        )

    return _damage
