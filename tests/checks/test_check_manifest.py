"""The check follows the manifest: new forms need their entry, older forms pass."""

from pathlib import Path

import pytest
from check_samples import DS, Damage, write_undeclared_sample

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.run import check_file

VIEW_END = "</datasource-dependencies>"
MANIFEST = "<document-format-change-manifest>"


def _date_filter(attribute: str) -> str:
    """Return a relative date filter on Order Date with the period in attribute."""
    return (
        f"<filter class='relative-date' column='[{DS}].[none:Order Date:qk]'"
        f" first-period='0' include-future='true' include-null='false'"
        f" last-period='0' {attribute}='month' />"
    )


def _with_filters(*attributes: str) -> tuple[str, str]:
    """Return the replacement that puts one date filter per attribute on Sheet 1."""
    filters = "".join(_date_filter(attribute) for attribute in attributes)
    return (VIEW_END, f"{VIEW_END}{filters}")


def _of(kind: str, found: list[Finding]) -> list[Finding]:
    return [f for f in found if f.kind == kind]


def test_period_type_without_entry_passes(damage: Damage) -> None:
    found = check_file(damage(_with_filters("period-type")))
    assert _of("schema", found) == []
    assert _of("date-filter", found) == []


def test_period_type_v2_without_entry_is_found(damage: Damage) -> None:
    found = _of("date-filter", check_file(damage(_with_filters("period-type-v2"))))
    assert [f.owner for f in found] == ["worksheet 'Sheet 1'"]


def test_two_v2_filters_on_one_sheet_give_one_finding(damage: Damage) -> None:
    path = damage(_with_filters("period-type-v2", "period-type-v2"))
    assert len(_of("date-filter", check_file(path))) == 1


@pytest.mark.parametrize("entry", ["ISO8601PeriodTypes", "ManifestByVersion"])
def test_period_type_v2_with_entry_passes(damage: Damage, entry: str) -> None:
    path = damage(_with_filters("period-type-v2"), (MANIFEST, f"{MANIFEST}<{entry} />"))
    found = check_file(path)
    assert _of("date-filter", found) == []
    assert _of("schema", found) == []


def test_period_type_with_entry_fails_the_schema(damage: Damage) -> None:
    # The schema copy renames period-type only when the entry is missing.
    path = damage(
        _with_filters("period-type"), (MANIFEST, f"{MANIFEST}<ISO8601PeriodTypes />")
    )
    assert _of("schema", check_file(path)) != []


def test_sheets_without_ids_and_entries_are_clean(tmp_path: Path) -> None:
    # The schema requires <simple-id> on a worksheet; without the entry it has none.
    assert check_file(write_undeclared_sample(tmp_path / "undeclared.twbx")) == []


@pytest.mark.parametrize(
    "entry", ["SheetIdentifierTracking", "WindowsPersistSimpleIdentifiers"]
)
def test_ids_without_their_entry_are_found(damage: Damage, entry: str) -> None:
    found = _of("simple-id", check_file(damage((f"<{entry} />", ""))))
    assert len(found) == 1
    assert found[0].owner == "workbook"
    assert entry in found[0].message


def test_declared_ids_pass(damage: Damage) -> None:
    assert _of("simple-id", check_file(damage())) == []


HEATMAP = ("<mark class='Automatic' />", "<mark class='Heatmap' />")


def test_heatmap_without_entry_is_found(damage: Damage) -> None:
    found = check_file(damage(HEATMAP))
    heatmap = _of("heatmap", found)
    assert [f.owner for f in heatmap] == ["workbook"]
    assert _of("schema", found) == []


@pytest.mark.parametrize("entry", ["Heatmap", "ManifestByVersion"])
def test_heatmap_with_entry_passes(damage: Damage, entry: str) -> None:
    found = check_file(damage(HEATMAP, (MANIFEST, f"{MANIFEST}<{entry} />")))
    assert _of("heatmap", found) == []
    assert _of("schema", found) == []
