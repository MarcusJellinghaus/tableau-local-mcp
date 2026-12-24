"""Shared fixtures: minimal workbooks, built per test because *.twb(x) is gitignored."""

import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest

import server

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


@pytest.fixture(autouse=True)
def clear_workbook_cache() -> Iterator[None]:
    """The server keeps parsed workbooks in a module-level cache."""
    server._workbook_cache.clear()
    yield
    server._workbook_cache.clear()


@pytest.fixture
def twb_path(tmp_path: Path) -> Path:
    """A minimal .twb with one datasource and two fields."""
    path = tmp_path / "sales.twb"
    path.write_text(MINIMAL_TWB, encoding="utf-8")
    return path


@pytest.fixture
def twbx_path(tmp_path: Path) -> Path:
    """A minimal .twbx: the .twb plus one other archive entry."""
    path = tmp_path / "sales.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("sales.twb", MINIMAL_TWB)
        archive.writestr("Image/logo.txt", "keep me")
    return path
