"""The data files a workbook refers to must be in its package."""

import zipfile
from pathlib import Path

import pytest
from check_samples import SAMPLE, Damage, replace_once, sample_xml

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.checks.run import check_file

EXTRACT_ON = "<extract count='-1' enabled='true'"
EXTRACT_OFF = "<extract count='-1' enabled='false'"
DIRECTORY = "directory='.'"
CAPTION_ZONE = (
    "<zone h='10000' id='5' name='Caption' type-v2='text' w='20000' x='0' y='90000' />"
)


def _data_files(found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.kind == "data-file"]


def _write(path: Path, xml: str, drop: str = "", add: tuple[str, ...] = ()) -> Path:
    """Write the sample to path with its .twb replaced, entries ending in drop left out."""
    with zipfile.ZipFile(SAMPLE) as old, zipfile.ZipFile(path, "w") as new:
        for name in old.namelist():
            if drop and name.endswith(drop):
                continue
            new.writestr(name, xml if name.endswith(".twb") else old.read(name))
        for name in add:
            new.writestr(name, b"data")
    return path


def _xml(*replacements: tuple[str, str]) -> str:
    xml = sample_xml()
    for old, new in replacements:
        xml = replace_once(xml, old, new)
    return xml


def _bitmap(param: str) -> tuple[str, str]:
    zone = (
        f"<zone h='10000' id='6' param='{param}' type-v2='bitmap' w='20000'"
        " x='80000' y='60000' />"
    )
    return (CAPTION_ZONE, f"{CAPTION_ZONE}{zone}")


def test_sample_with_its_extract_is_clean() -> None:
    assert check_file(SAMPLE) == []


def test_missing_extract_is_a_problem(tmp_path: Path) -> None:
    path = _write(tmp_path / "copy.twbx", sample_xml(), drop=".hyper")
    (finding,) = check_file(path)
    assert finding.severity == "problem"
    assert finding.kind == "data-file"
    assert finding.owner == "datasource 'demo'"
    assert finding.message.startswith("extract Data/tableau-temp/#TableauTemp_")
    assert finding.message.endswith(".hyper is not in the package")


def test_live_file_without_extract_is_a_warning(damage: Damage) -> None:
    found = check_file(damage((EXTRACT_ON, EXTRACT_OFF)))
    assert found == [
        Finding(
            "warning",
            "data-file",
            "datasource 'demo'",
            "file demo.csv is not in the package",
        )
    ]


@pytest.mark.parametrize(
    "directory", ["C:/Data", "C:\\Data", "/home/data", "\\\\server\\share"]
)
def test_absolute_live_file_is_not_checked(damage: Damage, directory: str) -> None:
    path = damage((EXTRACT_ON, EXTRACT_OFF), (DIRECTORY, f"directory='{directory}'"))
    assert check_file(path) == []


def _packed_without_extract(path: str) -> Finding:
    return Finding(
        "warning",
        "data-file",
        "datasource 'demo'",
        f"reads the packed file {path} without an extract; Tableau Public refuses such"
        " a workbook. Create it again with tableau_create_workbook.",
    )


@pytest.mark.parametrize("entry", ["Data/demo.csv", "data/DEMO.csv", "./Data/demo.csv"])
def test_packed_live_file_is_a_warning(tmp_path: Path, entry: str) -> None:
    xml = _xml((EXTRACT_ON, EXTRACT_OFF), (DIRECTORY, "directory='Data'"))
    path = _write(tmp_path / "copy.twbx", xml, add=(entry,))
    assert check_file(path) == [_packed_without_extract("Data/demo.csv")]


def test_live_file_with_backslashes_is_a_warning(tmp_path: Path) -> None:
    xml = _xml((EXTRACT_ON, EXTRACT_OFF), (DIRECTORY, "directory='Data\\Sub'"))
    path = _write(tmp_path / "copy.twbx", xml, add=("Data/Sub/demo.csv",))
    assert check_file(path) == [_packed_without_extract("Data/Sub/demo.csv")]


def test_packed_live_file_next_to_an_extract_is_clean(tmp_path: Path) -> None:
    xml = _xml((DIRECTORY, "directory='Data'"))
    path = _write(tmp_path / "copy.twbx", xml, add=("Data/demo.csv",))
    assert check_file(path) == []


def test_missing_image_is_a_warning(damage_rich: Damage) -> None:
    found = check_file(damage_rich(_bitmap("Image/logo.png")))
    assert found == [
        Finding(
            "warning",
            "data-file",
            "dashboard 'Dash'",
            "image Image/logo.png is not in the package",
        )
    ]


def test_packed_image_is_clean(damage_rich: Damage, tmp_path: Path) -> None:
    xml = read_twb(damage_rich(_bitmap("Image/logo.png"))).decode("utf-8")
    path = _write(tmp_path / "packed.twbx", xml, add=("Image/logo.png",))
    assert check_file(path) == []


def test_image_url_is_not_checked(damage_rich: Damage) -> None:
    assert check_file(damage_rich(_bitmap("https://example.com/logo.png"))) == []


def test_plain_twb_has_no_data_file_finding(
    damage_rich: Damage, tmp_path: Path
) -> None:
    xml = read_twb(damage_rich((EXTRACT_ON, EXTRACT_OFF), _bitmap("Image/logo.png")))
    path = tmp_path / "copy.twb"
    path.write_bytes(xml)
    assert _data_files(check_file(path)) == []
