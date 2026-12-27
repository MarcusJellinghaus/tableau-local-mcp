"""The independent workbook checker: finds each kind of damage, stays silent on valid files."""

import shutil
import zipfile
from collections.abc import Callable
from html import escape
from pathlib import Path

import pytest
from workbook_check import check_workbook, read_twb

SAMPLE = Path(__file__).parent / "sample_workbooks" / "basic" / "demo.twbx"
DS = "federated.07fu49913oy1311csguh715cu05l"
TABLE = "__tableau_internal_object_id__].[demo.csv_2E370E4F6944430B9447180FF6646519"
ROWS = f"<rows>[{DS}].[none:Product:nk]</rows>"
FIRST_INSTANCE = "<column-instance column='[Product]'"

PARAMETERS = """
<datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
  <aliases enabled='yes' />
  <column caption='Rate' datatype='real' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='2.0'>
    <calculation class='tableau' formula='2.0' />
  </column>
</datasource>"""

FILTER = f"""
<filter class='categorical' column='[{DS}].[none:Product:nk]'>
  <groupfilter function='level-members' level='[none:Product:nk]' />
</filter>
<slices><column>[{DS}].[none:Product:nk]</column></slices>"""

ACTIONS = """
<actions>
  <action caption='Filter' name='[Action1_A]'>
    <activation auto-clear='true' type='on-select' />
    <source dashboard='Dash' type='sheet' worksheet='Sheet 1' />
    <command command='tsc:tsl-filter'>
      <param name='special-fields' value='all' />
      <param name='target' value='Dash' />
    </command>
  </action>
  <action caption='All' name='[Action2_A]'>
    <activation auto-clear='true' type='on-select' />
    <source dashboard='Dash' type='sheet'><exclude-sheet name='Sheet 1' /></source>
    <command command='tsc:brush'>
      <param name='exclude' value='Sheet 1' />
      <param name='target' value='Dash' />
    </command>
  </action>
  <action caption='Web' name='[Action3_A]'>
    <source dashboard='Dash' type='sheet' />
    <command command='tsc:tsl-navigate'><param name='target' value='_blank' /></command>
  </action>
</actions>"""

DASHBOARD = f"""
<dashboards>
  <dashboard name='Dash'>
    <style />
    <size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />
    <zones>
      <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
        <zone h='90000' id='2' name='Sheet 1' w='80000' x='0' y='0' />
        <zone h='50000' id='3' name='Sheet 1' param='[{DS}].[none:Product:nk]' type-v2='filter' w='20000' x='80000' y='0' />
        <zone h='10000' id='4' param='[Parameters].[Parameter 1]' type-v2='paramctrl' w='20000' x='80000' y='50000' />
        <zone h='10000' id='5' name='Caption' type-v2='text' w='20000' x='0' y='90000' />
      </zone>
    </zones>
    <devicelayouts>
      <devicelayout name='Phone'>
        <size sizing-mode='vscroll' />
        <zones><zone h='900000' id='2' name='Sheet 1' w='100000' x='0' y='0' /></zones>
      </devicelayout>
    </devicelayouts>
    <simple-id uuid='{{11111111-1111-4111-8111-111111111111}}' />
  </dashboard>
</dashboards>"""

DASHBOARD_WINDOW = """
<window class='dashboard' name='Dash'>
  <viewpoints><viewpoint name='Sheet 1' /></viewpoints>
  <active id='-1' />
  <simple-id uuid='{22222222-2222-4222-8222-222222222222}' />
</window>"""

Damage = Callable[..., Path]


def _replace(text: str, old: str, new: str) -> str:
    assert old in text, f"{old!r} is not in the workbook"
    return text.replace(old, new, 1)


def _write(path: Path, xml: str) -> Path:
    """Write the sample to path with its .twb replaced."""
    with zipfile.ZipFile(SAMPLE) as old, zipfile.ZipFile(path, "w") as new:
        for name in old.namelist():
            new.writestr(name, xml if name.endswith(".twb") else old.read(name))
    return path


@pytest.fixture
def damage(tmp_path: Path) -> Damage:
    """Write a copy of the sample with (old, new) replacements in its XML."""

    def _damage(*replacements: tuple[str, str]) -> Path:
        xml = read_twb(SAMPLE).decode("utf-8")
        for old, new in replacements:
            xml = _replace(xml, old, new)
        return _write(tmp_path / "copy.twbx", xml)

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


def _calculation(name: str, formula: str) -> str:
    return (
        f"<column caption='{name}' datatype='real' name='[Calculation_{name}]'"
        " role='measure' type='quantitative'>"
        f"<calculation class='tableau' formula='{escape(formula)}' /></column>"
    )


def _with_columns(columns: str) -> tuple[str, str]:
    return ("<extract count", f"{columns}<extract count")


def test_sample_is_clean() -> None:
    assert check_workbook(SAMPLE, SAMPLE) == []


def test_plain_twb_is_clean(tmp_path: Path) -> None:
    path = tmp_path / "demo.twb"
    path.write_bytes(read_twb(SAMPLE))
    assert check_workbook(path, SAMPLE) == []


def test_filter_dashboard_and_actions_are_clean(damage_rich: Damage) -> None:
    assert check_workbook(damage_rich(), SAMPLE) == []


@pytest.mark.parametrize(
    ("replacement", "problem"),
    [
        (("<style />", "<nonsense />"), "schema: line"),
        (("<window class='worksheet'", "<window class='sheet'"), "schema: line"),
        (
            ("<worksheet name='Sheet 1'", "<worksheet name='New'"),
            "no window for sheet: New",
        ),
        (
            ("<worksheet name='Sheet 1'", "<worksheet name='New'"),
            "window without a sheet: Sheet 1",
        ),
        (
            (
                "785EA3AA-3DA4-4CCE-9667-F9E263BF3AC1",
                "7437156D-638A-4C29-A3DE-0EC0F7B9E857",
            ),
            "duplicate uuid: {7437156D",
        ),
        (
            (ROWS, f"<rows>[{DS}].[none:Region:nk]</rows>"),
            "[none:Region:nk] is used but",
        ),
        ((ROWS, "<rows>[gone].[none:Product:nk]</rows>"), "unknown datasource [gone]"),
        ((ROWS, "<rows>[none:Product:nk]</rows>"), "not a [datasource].[field]"),
        ((ROWS, "<rows>Product</rows>"), "rows holds 'Product' beside fields"),
        ((".[Multiple Values]", ".[sum:Gone:qk]"), "[sum:Gone:qk] is used but"),
        (
            (FIRST_INSTANCE, "<column-instance column='[Gone]'"),
            "[none:Product:nk] is based on unknown field [Gone]",
        ),
        (
            (
                "<datasource-dependencies datasource='federated.",
                "<datasource-dependencies datasource='gone.",
            ),
            "unknown datasource [gone.",
        ),
        (
            _with_columns(_calculation("A", "SUM([Gone])")),
            "'A' uses unknown field [Gone]",
        ),
        (
            _with_columns(_calculation("A", "[Bob's] + [Amount] + 'x'")),
            "'A' uses unknown field [Bob's]",
        ),
        (
            _with_columns(_calculation("A", "SUM([Amount")),
            "'A' has an unmatched bracket: 'SUM([Amount'",
        ),
        (
            _with_columns(_calculation("A", "SUM(Amount]) // [x]")),
            "'A' has an unmatched bracket",
        ),
        (
            # A saved formula names other calculations by internal name, not by caption.
            _with_columns(_calculation("Net", "[Amount]") + _calculation("A", "[Net]")),
            "'A' uses unknown field [Net]",
        ),
        (
            (
                "<thumbnail ",
                "<thumbnail height='1' name='Gone' width='1' /><thumbnail ",
            ),
            "thumbnail without a sheet: Gone",
        ),
        (
            _with_columns(_calculation("A", "[Parameters].[Rate]")),
            "'A' uses unknown datasource [Parameters]",
        ),
        (
            _with_columns(_calculation("A", "1") + _calculation("A", "2")),
            "duplicate field: [Calculation_A]",
        ),
        (
            _with_columns(
                "<column datatype='string' name='[G]' role='dimension' type='nominal'>"
                "<calculation class='categorical-bin' column='[Gone]' new-bin='true' />"
                "</column>"
            ),
            "'[G]' uses unknown field [Gone]",
        ),
    ],
)
def test_damage_is_found(
    damage: Damage, replacement: tuple[str, str], problem: str
) -> None:
    problems = check_workbook(damage(replacement))
    assert any(problem in text for text in problems), problems


@pytest.mark.parametrize(
    ("replacement", "problem"),
    [
        (("<dashboard name='Dash'", "<dashboard name='Sheet 1'"), "duplicate sheet or"),
        (("id='2' name='Sheet 1'", "id='2' name='Gone'"), "zone 2 shows unknown sheet"),
        (("id='3'", "id='2'"), "duplicate zone id: 2"),
        (("x='80000'", "x='90000'"), "zone 3 is outside the dashboard"),
        (("x='80000'", "x='-1'"), "zone 3 is outside the dashboard"),
        (
            (f"param='[{DS}].[none:Product:nk]'", f"param='[{DS}].[none:Region:nk]'"),
            "zone 3 (filter): [none:Region:nk] is used but",
        ),
        (
            ("param='[Parameters].[Parameter 1]'", "param='[Parameters].[Rate]'"),
            "zone 4 (paramctrl): [Rate] is used but",
        ),
        (
            ("type='sheet' worksheet='Sheet 1'", "type='sheet' worksheet='Gone'"),
            "action 'Filter': unknown sheet or dashboard 'Gone'",
        ),
        (("<source dashboard='Dash'", "<source dashboard='Gone'"), "action 'Filter'"),
        (
            ("<exclude-sheet name='Sheet 1'", "<exclude-sheet name='Gone'"),
            "action 'All'",
        ),
        (
            ("name='exclude' value='Sheet 1'", "name='exclude' value='Gone'"),
            "action 'All'",
        ),
        (
            ("name='target' value='Dash'", "name='target' value='Gone'"),
            "action 'Filter'",
        ),
        (
            (
                f"<filter class='categorical' column='[{DS}].[none:Product:nk]'",
                f"<filter class='categorical' column='[{DS}].[none:Region:nk]'",
            ),
            "[none:Region:nk] is used but",
        ),
    ],
)
def test_dashboard_damage_is_found(
    damage_rich: Damage, replacement: tuple[str, str], problem: str
) -> None:
    problems = check_workbook(damage_rich(replacement))
    assert any(problem in text for text in problems), problems


DASH_WINDOW = "<window class='dashboard' name='Dash'"
SECOND_DASH_WINDOW = (
    "<window class='dashboard' name='Dash'>"
    "<simple-id uuid='{33333333-3333-4333-8333-333333333333}' /></window>"
)


@pytest.mark.parametrize(
    ("replacements", "problems"),
    [
        (
            [(DASH_WINDOW, "<window class='worksheet' name='Dash'")],
            ["no window for sheet: Dash", "window without a sheet: Dash"],
        ),
        (
            [("</windows>", f"{SECOND_DASH_WINDOW}</windows>")],
            ["2 windows for sheet: Dash"],
        ),
        (
            [
                ("<dashboard name='Dash'", "<dashboard name='SHEET 1'"),
                (DASH_WINDOW, "<window class='dashboard' name='SHEET 1'"),
            ],
            ["duplicate sheet or dashboard name: sheet 1"],
        ),
        (
            # A worksheet whose window became a dashboard's, beside a dashboard that
            # differs from it only in case
            [
                ("<window class='worksheet'", "<window class='dashboard'"),
                ("<dashboard name='Dash'", "<dashboard name='sheet 1'"),
                (DASH_WINDOW, "<window class='dashboard' name='sheet 1'"),
            ],
            [
                "no window for sheet: Sheet 1",
                "duplicate sheet or dashboard name: sheet 1",
            ],
        ),
    ],
)
def test_window_and_case_damage_is_found(
    damage_rich: Damage, replacements: list[tuple[str, str]], problems: list[str]
) -> None:
    found = check_workbook(damage_rich(*replacements))
    for problem in problems:
        assert any(problem in text for text in found), found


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
    assert check_workbook(path) == []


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
    assert check_workbook(damage((ROWS, f"<rows>{shelf}</rows>"))) == []


NEW_SORT_TAGS = ("computed-sort", "manual-sort", "natural-sort", "alphabetic-sort")
MANIFEST = "<document-format-change-manifest>"


def _with_sorts(*tags: str) -> tuple[str, str]:
    """Put a new-format sort of each tag into Sheet 1's view."""
    sorts = "".join(
        f"<{tag} column='[{DS}].[none:Product:nk]' direction='ASC' />" for tag in tags
    )
    return ("</datasource-dependencies>", f"</datasource-dependencies>{sorts}")


def _manifest_messages(problems: list[str]) -> list[str]:
    return [text for text in problems if text.startswith("manifest:")]


@pytest.mark.parametrize("tag", NEW_SORT_TAGS)
def test_new_sort_format_without_manifest_entry_is_found(
    damage: Damage, tag: str
) -> None:
    problems = check_workbook(damage(_with_sorts(tag)))
    (message,) = _manifest_messages(problems)
    assert message.startswith("manifest: SortTagCleanup missing"), problems
    assert tag in message


def test_several_new_sort_tags_give_one_manifest_message(damage: Damage) -> None:
    problems = check_workbook(damage(_with_sorts("computed-sort", "natural-sort")))
    (message,) = _manifest_messages(problems)
    assert "computed-sort" in message and "natural-sort" in message


@pytest.mark.parametrize("entry", ["<SortTagCleanup />", "<ManifestByVersion />"])
def test_new_sort_format_with_manifest_entry_is_clean(
    damage: Damage, entry: str
) -> None:
    path = damage(_with_sorts(*NEW_SORT_TAGS), (MANIFEST, f"{MANIFEST}{entry}"))
    assert _manifest_messages(check_workbook(path)) == []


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
    assert check_workbook(changed, original) == [
        f"package: entry {name} added, removed or changed"
        for name in ("a.txt", "b.txt", "new.txt")
    ]


def test_broken_entry_is_found(tmp_path: Path) -> None:
    path = tmp_path / "broken.twbx"
    shutil.copy(SAMPLE, path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("Data/note.txt", "some stored text")
    path.write_bytes(path.read_bytes().replace(b"stored", b"STORED"))
    assert check_workbook(path, SAMPLE)[0] == "package: broken entry Data/note.txt"


def test_unreadable_file_is_a_problem_not_an_exception(tmp_path: Path) -> None:
    whole = SAMPLE.read_bytes()
    contents = {
        "truncated.twbx": whole[: len(whole) // 2],
        "text.twbx": b"no zip",
        "empty.twb": b"",
        "broken.twb": read_twb(SAMPLE)[:-50],
        "missing.twb": None,
    }
    for name, content in contents.items():
        path = tmp_path / name
        if content is not None:
            path.write_bytes(content)
        (problem,) = check_workbook(path)
        assert problem.startswith("can't read the file: "), name


def test_archive_must_hold_one_twb(tmp_path: Path) -> None:
    path = tmp_path / "two.twbx"
    shutil.copy(SAMPLE, path)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("second.twb", "<workbook />")
    (problem,) = check_workbook(path)
    assert "must hold one .twb" in problem


def test_other_xml_is_a_problem_not_an_exception(tmp_path: Path) -> None:
    path = tmp_path / "other.twb"
    path.write_text("<html><!-- [x] --></html>", encoding="utf-8")
    assert check_workbook(path)[0].startswith("schema: ")
