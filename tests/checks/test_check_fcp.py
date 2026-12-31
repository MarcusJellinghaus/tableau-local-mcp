"""Feature-flag names (`_.fcp.X.true...`/`false...`) are cleaned before every check."""

from check_samples import DS, Damage
from lxml import etree

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import clean_fcp, read_twb
from tableau_local_mcp.checks.run import check_file, check_root

WORKSHEET = "<worksheet name='Sheet 1'"
MANIFEST = "<document-format-change-manifest>"
FILTER_ZONE = f"param='[{DS}].[none:Product:nk]' type-v2='filter'"
SORT = f"<computed-sort column='[{DS}].[none:Product:nk]' direction='ASC' />"


def _kinds(found: list[Finding], kind: str) -> list[Finding]:
    return [f for f in found if f.kind == kind]


def test_prefixed_attributes_give_no_schema_finding(damage: Damage) -> None:
    path = damage(
        (
            WORKSHEET,
            "<worksheet _.fcp.Named.true...name='Sheet 1'"
            " _.fcp.Gone.false...nonsense='1'",
        )
    )
    assert check_file(path) == []


def test_prefixed_manifest_entry_declares_the_sort(damage: Damage) -> None:
    path = damage(
        ("</datasource-dependencies>", f"</datasource-dependencies>{SORT}"),
        (MANIFEST, f"{MANIFEST}<_.fcp.Sorts.true...SortTagCleanup />"),
    )
    assert _kinds(check_file(path), "manifest") == []


def test_true_prefixed_zone_kind_is_still_checked(damage_rich: Damage) -> None:
    path = damage_rich(
        (
            FILTER_ZONE,
            f"param='[{DS}].[none:Region:nk]' _.fcp.Sets.true...type-v2='filter'",
        )
    )
    messages = [f.message for f in _kinds(check_file(path), "zone")]
    assert any(m.startswith("item 3 (filter): [none:Region:nk]") for m in messages)


def test_false_prefixed_duplicate_attribute_gives_nothing(damage_rich: Damage) -> None:
    path = damage_rich(
        (
            FILTER_ZONE,
            f"{FILTER_ZONE} _.fcp.Old.false...param='[{DS}].[none:Region:nk]'",
        ),
        (WORKSHEET, f"{WORKSHEET} _.fcp.Old.false...name='Other'"),
    )
    assert check_file(path) == []


def test_false_prefixed_element_is_dropped(damage: Damage) -> None:
    path = damage(("<style />", "<style /><_.fcp.Gone.false...nonsense a='1' />"))
    assert check_file(path) == []


def test_true_prefixed_element_is_unprefixed(damage: Damage) -> None:
    assert check_file(damage(("<style />", "<_.fcp.Styled.true...style />"))) == []


def test_tail_of_a_dropped_element_is_kept() -> None:
    root = etree.fromstring(
        "<a>x<b />1<_.fcp.F.false...c>in</_.fcp.F.false...c>2<_.fcp.F.false...d />3</a>"
    )
    assert etree.tostring(clean_fcp(root)) == b"<a>x<b/>123</a>"
    first = etree.fromstring("<a>x<_.fcp.F.false...c />1</a>")
    assert etree.tostring(clean_fcp(first)) == b"<a>x1</a>"


def test_values_and_text_are_not_cleaned() -> None:
    root = etree.fromstring(
        "<a v='_.fcp.F.false...x'>_.fcp.F.true...y<_.fcp.F.true...b"
        " _.fcp.F.true...n='1' /><!-- _.fcp.F.false...c --></a>"
    )
    assert etree.tostring(clean_fcp(root)) == (
        b'<a v="_.fcp.F.false...x">_.fcp.F.true...y<b n="1"/>'
        b"<!-- _.fcp.F.false...c --></a>"
    )


def test_tree_passed_to_check_root_is_unchanged(damage: Damage) -> None:
    path = damage(
        (WORKSHEET, "<worksheet _.fcp.Named.true...name='Sheet 1'"),
        ("<style />", "<style /><_.fcp.Gone.false...nonsense />"),
    )
    root = etree.fromstring(read_twb(path))
    before = etree.tostring(root)
    assert check_root(root) == []
    assert etree.tostring(root) == before
