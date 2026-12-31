"""The workbook checker: finds each kind of damage, stays silent on valid files."""

import shutil
import zipfile
from html import escape
from pathlib import Path

import pytest
from check_samples import DS, FIRST_INSTANCE, ROWS, SAMPLE, TABLE, Damage

from tableau_local_mcp.checks.findings import Finding, problems
from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.read import read_package, read_twb
from tableau_local_mcp.checks.run import check_file


def _calculation(name: str, formula: str) -> str:
    return (
        f"<column caption='{name}' datatype='real' name='[Calculation_{name}]'"
        " role='measure' type='quantitative'>"
        f"<calculation class='tableau' formula='{escape(formula)}' /></column>"
    )


def _with_columns(columns: str) -> tuple[str, str]:
    return ("<extract count", f"{columns}<extract count")


def _has(found: list[Finding], kind: str, part: str) -> bool:
    """Tell whether a finding of this kind holds part in its owner and message."""
    return any(f.kind == kind and part in f.text for f in found)


def test_finding_key_text_and_problems() -> None:
    problem = Finding("problem", "zone", "dashboard 'Dash'", "zone 2 shows x")
    warning = Finding("warning", "schema", "workbook", "line 1: y")
    assert problem.key == ("zone", "dashboard 'Dash'", "zone 2 shows x")
    assert problem.text == "dashboard 'Dash': zone 2 shows x"
    assert problems([warning, problem, warning]) == [problem]


def test_sample_is_clean() -> None:
    assert check_file(SAMPLE) == []
    assert package_changes(SAMPLE, SAMPLE) == []


def test_plain_twb_is_clean(tmp_path: Path) -> None:
    path = tmp_path / "demo.twb"
    path.write_bytes(read_twb(SAMPLE))
    assert check_file(path) == []
    assert package_changes(path, SAMPLE) == []


def test_read_twb_and_read_package_take_the_first_of_two_twb(tmp_path: Path) -> None:
    path = tmp_path / "two.twbx"
    shutil.copyfile(SAMPLE, path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("other.twb", "<workbook />")
    root, _, found = read_package(path)
    assert root is not None
    assert read_twb(path) == read_twb(SAMPLE)
    assert root.tag == "workbook" and len(root) > 0
    assert [f.kind for f in found] == ["package"]


def test_filter_dashboard_and_actions_are_clean(damage_rich: Damage) -> None:
    assert check_file(damage_rich()) == []


@pytest.mark.parametrize(
    ("replacement", "kind", "part"),
    [
        (("<style />", "<nonsense />"), "schema", "Element 'nonsense'"),
        (
            ("<window class='worksheet'", "<window class='sheet'"),
            "schema",
            "workbook: /workbook/windows/window: Element 'window', attribute 'class'",
        ),
        (
            ("<worksheet name='Sheet 1'", "<worksheet name='New'"),
            "window",
            "worksheet 'New': has no window",
        ),
        (
            ("<worksheet name='Sheet 1'", "<worksheet name='New'"),
            "window",
            "workbook: window without a sheet: Sheet 1",
        ),
        (
            (
                "785EA3AA-3DA4-4CCE-9667-F9E263BF3AC1",
                "7437156D-638A-4C29-A3DE-0EC0F7B9E857",
            ),
            "name",
            "duplicate uuid: {7437156D",
        ),
        (
            (ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>"),
            "shelf",
            "worksheet 'Sheet 1': [none:Region:nk] is used but",
        ),
        (
            (ROWS, "<rows>[gone].[none:Product:nk]</rows>"),
            "shelf",
            "unknown datasource [gone]",
        ),
        (
            (ROWS, "<rows>[none:Product:nk]</rows>"),
            "shelf",
            "not a [datasource].[field]",
        ),
        ((ROWS, "<rows>Product</rows>"), "shelf", "rows holds 'Product' beside fields"),
        (
            (".[Multiple Values]", ".[sum:Gone:qk]"),
            "encoding",
            "[sum:Gone:qk] is used but",
        ),
        (
            (FIRST_INSTANCE, "<column-instance column='[Gone]'"),
            "column-instance",
            "[none:Product:nk] is based on unknown field [Gone]",
        ),
        (
            (
                "<datasource-dependencies datasource='federated.",
                "<datasource-dependencies datasource='gone.",
            ),
            "column-instance",
            "unknown datasource [gone.",
        ),
        (
            _with_columns(_calculation("A", "SUM([Gone])")),
            "formula",
            "field 'A': uses unknown field [Gone]",
        ),
        (
            _with_columns(_calculation("A", "[Bob's] + [Amount] + 'x'")),
            "formula",
            "field 'A': uses unknown field [Bob's]",
        ),
        (
            _with_columns(_calculation("A", "SUM([Amount")),
            "formula",
            "field 'A': has an unmatched bracket: 'SUM([Amount'",
        ),
        (
            _with_columns(_calculation("A", "SUM(Amount]) // [x]")),
            "formula",
            "field 'A': has an unmatched bracket",
        ),
        (
            # A saved formula names other calculations by internal name, not by caption.
            _with_columns(_calculation("Net", "[Amount]") + _calculation("A", "[Net]")),
            "formula",
            "field 'A': uses unknown field [Net]",
        ),
        (
            (
                "<thumbnail ",
                "<thumbnail height='1' name='Gone' width='1' /><thumbnail ",
            ),
            "thumbnail",
            "thumbnail without a sheet: Gone",
        ),
        (
            _with_columns(_calculation("A", "[Parameters].[Rate]")),
            "formula",
            "field 'A': uses unknown datasource [Parameters]",
        ),
        (
            _with_columns(_calculation("A", "1") + _calculation("A", "2")),
            "name",
            "duplicate field: [Calculation_A]",
        ),
        (
            _with_columns(
                "<column datatype='string' name='[G]' role='dimension' type='nominal'>"
                "<calculation class='categorical-bin' column='[Gone]' new-bin='true' />"
                "</column>"
            ),
            "formula",
            "field '[G]': uses unknown field [Gone]",
        ),
    ],
)
def test_damage_is_found(
    damage: Damage, replacement: tuple[str, str], kind: str, part: str
) -> None:
    found = check_file(damage(replacement))
    assert _has(found, kind, part), found


@pytest.mark.parametrize(
    ("replacement", "kind", "part"),
    [
        (
            ("<dashboard name='Dash'", "<dashboard name='Sheet 1'"),
            "name",
            "duplicate sheet or",
        ),
        (
            ("id='2' name='Sheet 1'", "id='2' name='Gone'"),
            "zone",
            "dashboard 'Dash': item 2 shows unknown sheet 'Gone'",
        ),
        (("id='3'", "id='2'"), "zone", "duplicate item id: 2"),
        (("x='80000'", "x='90000'"), "zone", "item 3 is outside the dashboard"),
        (("x='80000'", "x='-1'"), "zone", "item 3 is outside the dashboard"),
        (
            (f"param='[{DS}].[none:Product:nk]'", f"param='[{DS}].[none:Region:nk]'"),
            "zone",
            "item 3 (filter): [none:Region:nk] is used but",
        ),
        (
            ("param='[Parameters].[Parameter 1]'", "param='[Parameters].[Rate]'"),
            "zone",
            "item 4 (paramctrl): [Rate] is used but",
        ),
        (
            ("type='sheet' worksheet='Sheet 1'", "type='sheet' worksheet='Gone'"),
            "action",
            "action 'Filter': unknown sheet or dashboard 'Gone'",
        ),
        (
            ("<source dashboard='Dash'", "<source dashboard='Gone'"),
            "action",
            "action 'Filter'",
        ),
        (
            ("<exclude-sheet name='Sheet 1'", "<exclude-sheet name='Gone'"),
            "action",
            "action 'All'",
        ),
        (
            ("name='exclude' value='Sheet 1'", "name='exclude' value='Gone'"),
            "action",
            "action 'All'",
        ),
        (
            ("name='target' value='Dash'", "name='target' value='Gone'"),
            "action",
            "action 'Filter'",
        ),
        (
            (
                f"<filter class='categorical' column='[{DS}].[none:Product:nk]'",
                f"<filter class='categorical' column='[{DS}].[none:Region:nk]'",
            ),
            "filter",
            "worksheet 'Sheet 1': [none:Region:nk] is used but",
        ),
        (
            (
                f"<slices><column>[{DS}].[none:Product:nk]",
                f"<slices><column>[{DS}].[none:Region:nk]",
            ),
            "filter",
            "[none:Region:nk] is used but",
        ),
    ],
)
def test_dashboard_damage_is_found(
    damage_rich: Damage, replacement: tuple[str, str], kind: str, part: str
) -> None:
    found = check_file(damage_rich(replacement))
    assert _has(found, kind, part), found


DASH_WINDOW = "<window class='dashboard' name='Dash'"
SECOND_DASH_WINDOW = (
    "<window class='dashboard' name='Dash'>"
    "<simple-id uuid='{33333333-3333-4333-8333-333333333333}' /></window>"
)
DUPLICATE_SHEET_1 = ("name", "workbook", "duplicate sheet or dashboard name: sheet 1")


@pytest.mark.parametrize(
    ("replacements", "keys"),
    [
        (
            [(DASH_WINDOW, "<window class='worksheet' name='Dash'")],
            [
                ("window", "dashboard 'Dash'", "has no window"),
                ("window", "workbook", "window without a sheet: Dash"),
            ],
        ),
        (
            [("</windows>", f"{SECOND_DASH_WINDOW}</windows>")],
            [("window", "dashboard 'Dash'", "has 2 windows")],
        ),
        (
            [
                ("<dashboard name='Dash'", "<dashboard name='SHEET 1'"),
                (DASH_WINDOW, "<window class='dashboard' name='SHEET 1'"),
            ],
            [DUPLICATE_SHEET_1],
        ),
        (
            # A worksheet whose window became a dashboard's, beside a dashboard that
            # differs from it only in case
            [
                ("<window class='worksheet'", "<window class='dashboard'"),
                ("<dashboard name='Dash'", "<dashboard name='sheet 1'"),
                (DASH_WINDOW, "<window class='dashboard' name='sheet 1'"),
            ],
            [("window", "worksheet 'Sheet 1'", "has no window"), DUPLICATE_SHEET_1],
        ),
    ],
)
def test_window_and_case_damage_is_found(
    damage_rich: Damage,
    replacements: list[tuple[str, str]],
    keys: list[tuple[str, str, str]],
) -> None:
    found = check_file(damage_rich(*replacements))
    assert set(keys) <= {f.key for f in found}, found


DASH_SIZE = "<size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />"
PHONE_SIZE = "<size sizing-mode='vscroll' />"
HALF_RANGE = "<size minwidth='800' sizing-mode='range' />"


def test_range_size_with_half_a_bound_is_found(damage_rich: Damage) -> None:
    found = check_file(damage_rich((DASH_SIZE, HALF_RANGE)))
    assert [f.key for f in found if f.kind == "dashboard-size"] == [
        (
            "dashboard-size",
            "dashboard 'Dash'",
            "range size has minwidth without minheight",
        )
    ]


@pytest.mark.parametrize(
    "replacement",
    [
        (DASH_SIZE, "<size minheight='600' minwidth='800' sizing-mode='range' />"),
        (PHONE_SIZE, HALF_RANGE),
    ],
    ids=["complete_bound", "phone_layout"],
)
def test_range_size_complete_or_on_phone_is_clean(
    damage_rich: Damage, replacement: tuple[str, str]
) -> None:
    assert check_file(damage_rich(replacement)) == []


def test_equal_findings_are_kept(damage: Damage) -> None:
    ref = f"[{DS}].[none:Region:nk]"
    found = check_file(damage((ROWS, f"<rows>({ref} / {ref})</rows>")))
    message = "[none:Region:nk] is used but not declared"
    assert [f.message for f in found].count(message) == 2, found


@pytest.mark.parametrize(
    "formula",
    [
        "[Calculation_Base] * 2",
        "[Parameters].[Parameter 1] * [Amount]",
        "IF [Region] = \"[Gone]\" THEN 'it''s [Gone]' END",
        "// [Gone] isn't used\r\nSUM([Amount]) /* [Gone]\r\n[Gone] */",
        f"COUNT([{TABLE}])",
        f"SUM([{DS}].[Amount])",
        "[Bob's]] sales] + [Amount] + LEN('[Gone]')",
        "{FIXED [Region] : SUM([Amount])}",
        "LEN('[open') + LEN(\"]\") /* [ */ + [Amount] // [open",
    ],
)
def test_valid_formula_is_clean(damage_rich: Damage, formula: str) -> None:
    columns = _calculation("Base", "[Amount]") + _calculation("Test", formula)
    columns += (
        "<column datatype='real' name=\"[Bob's]] sales]\" role='measure'"
        " type='quantitative'><calculation class='tableau' formula='1' /></column>"
    )
    path = damage_rich(_with_columns(columns.replace("\r\n", "&#13;&#10;")))
    assert check_file(path) == []


@pytest.mark.parametrize(
    "shelf",
    [
        f"([{DS}].[none:Product:nk] / [{DS}].[:Measure Names])",
        f"([{DS}].[sum:Amount:qk] + [{DS}].[Latitude (generated)])",
        f"[{DS}].[__tableau_internal_object_id__]"
        ".[cnt:demo.csv_2E370E4F6944430B9447180FF6646519:qk]",
    ],
)
def test_valid_shelf_is_clean(damage: Damage, shelf: str) -> None:
    assert check_file(damage((ROWS, f"<rows>{shelf}</rows>"))) == []


NEW_SORT_TAGS = ("computed-sort", "manual-sort", "natural-sort", "alphabetic-sort")
MANIFEST = "<document-format-change-manifest>"


def _with_sorts(*tags: str) -> tuple[str, str]:
    """Put a new-format sort of each tag into Sheet 1's view."""
    sorts = "".join(
        f"<{tag} column='[{DS}].[none:Product:nk]' direction='ASC' />" for tag in tags
    )
    return ("</datasource-dependencies>", f"</datasource-dependencies>{sorts}")


def _manifest(found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.kind == "manifest"]


@pytest.mark.parametrize("tag", NEW_SORT_TAGS)
def test_new_sort_format_without_manifest_entry_is_found(
    damage: Damage, tag: str
) -> None:
    found = check_file(damage(_with_sorts(tag)))
    (finding,) = _manifest(found)
    assert finding.owner == "workbook"
    assert finding.message.startswith("SortTagCleanup missing"), found
    assert tag in finding.message


def test_several_new_sort_tags_give_one_manifest_finding(damage: Damage) -> None:
    found = check_file(damage(_with_sorts("computed-sort", "natural-sort")))
    (finding,) = _manifest(found)
    assert "computed-sort" in finding.message and "natural-sort" in finding.message


@pytest.mark.parametrize("entry", ["<SortTagCleanup />", "<ManifestByVersion />"])
def test_new_sort_format_with_manifest_entry_is_clean(
    damage: Damage, entry: str
) -> None:
    path = damage(_with_sorts(*NEW_SORT_TAGS), (MANIFEST, f"{MANIFEST}{entry}"))
    assert _manifest(check_file(path)) == []


def test_changed_and_missing_entries_are_found(tmp_path: Path) -> None:
    original, changed = tmp_path / "original.twbx", tmp_path / "changed.twbx"
    for path, entries in (
        (original, {"a.txt": "a", "b.txt": "b", "same.txt": "same"}),
        (changed, {"a.txt": "other", "new.txt": "new", "same.txt": "same"}),
    ):
        shutil.copy(SAMPLE, path)
        with zipfile.ZipFile(path, "a") as archive:
            for name, text in entries.items():
                archive.writestr(name, text)
    assert package_changes(changed, original) == [
        f"package: entry {name} added, removed or changed"
        for name in ("a.txt", "b.txt", "new.txt")
    ]


def test_broken_archive_has_no_package_changes(tmp_path: Path) -> None:
    broken = tmp_path / "broken.twbx"
    broken.write_bytes(b"broken")
    assert package_changes(broken, SAMPLE) == []
    assert package_changes(SAMPLE, broken) == []


def test_broken_entry_is_found(tmp_path: Path) -> None:
    path = tmp_path / "broken.twbx"
    shutil.copy(SAMPLE, path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("Data/note.txt", "some stored text")
    path.write_bytes(path.read_bytes().replace(b"stored", b"STORED"))
    assert check_file(path) == [
        Finding("problem", "package", "package", "broken entry Data/note.txt")
    ]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("truncated.twbx", SAMPLE.read_bytes()[: len(SAMPLE.read_bytes()) // 2]),
        ("text.twbx", b"no zip"),
        ("empty.twb", b""),
        ("broken.twb", read_twb(SAMPLE)[:-50]),
    ],
)
def test_unreadable_file_is_a_finding_not_an_exception(
    tmp_path: Path, name: str, content: bytes
) -> None:
    path = tmp_path / name
    path.write_bytes(content)
    (finding,) = check_file(path)
    assert finding.kind == "unreadable", finding
    assert finding.message.startswith("can't read the file: "), finding
    assert name not in finding.message and str(tmp_path) not in finding.message


@pytest.mark.parametrize("name", ["missing.twb", "missing.twbx"])
def test_missing_file_raises(tmp_path: Path, name: str) -> None:
    with pytest.raises(OSError):
        check_file(tmp_path / name)


def test_second_twb_is_one_finding_and_the_first_is_checked(tmp_path: Path) -> None:
    path = tmp_path / "two.twbx"
    shutil.copy(SAMPLE, path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("second.twb", "<nonsense />")
    (finding,) = check_file(path)
    assert (finding.kind, finding.owner) == ("package", "package")
    assert "must hold one .twb" in finding.message
    assert "second.twb" in finding.message


def test_package_without_twb_is_one_finding(tmp_path: Path) -> None:
    path = tmp_path / "none.twbx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Data/note.txt", "text")
    (finding,) = check_file(path)
    assert finding.key == (
        "package",
        "package",
        "the package must hold one .twb, found []",
    )


def test_other_xml_is_a_finding_not_an_exception(tmp_path: Path) -> None:
    path = tmp_path / "other.twb"
    path.write_text("<html><!-- [x] --></html>", encoding="utf-8")
    found = check_file(path)[0]
    assert (found.kind, found.severity, found.owner) == (
        "schema",
        "problem",
        "workbook",
    )
