"""Tests for the measures a sheet shows through Measure Values."""

import shutil
from pathlib import Path

import pytest
from field_uses_book import _book, _ds, _uses
from llm_test_setups import SAMPLE, _edit
from lxml import etree

from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.field_reading import (
    _all_fields,
    _instance_columns,
    _instance_label,
)
from tableau_local_mcp.field_uses import _find_uses, _measure_values


def _instance(derivation: str, column: str = "Amount") -> str:
    return (
        f"<column-instance column='[{column}]' derivation='{derivation}' "
        f"name='[{derivation.lower()}:{column}:qk]' pivot='key' type='quantitative' />"
    )


def _deps(*instances: str) -> str:
    return (
        "<datasource-dependencies datasource='federated.x'>"
        + "".join(instances)
        + "</datasource-dependencies>"
    )


def _column(
    name: str, datatype: str = "real", role: str = "measure", kind: str = "quantitative"
) -> str:
    return (
        f"<column datatype='{datatype}' name='[{name}]' role='{role}' type='{kind}' />"
    )


def _panes(*encodings: str) -> str:
    return f"<panes><pane><encodings>{''.join(encodings)}</encodings></pane></panes>"


_MULTIPLE_TEXT = "<text column='[federated.x].[Multiple Values]' />"
_REGION_INSTANCE = (
    "<column-instance column='[Region]' derivation='None' "
    "name='[none:Region:nk]' pivot='key' type='nominal' />"
)


def _sheet_1(root: etree._Element) -> etree._Element:
    found = root.find("./worksheets/worksheet[@name='Sheet 1']")
    assert found is not None
    return found


def test_measure_values_listed_by_measure_names_filter() -> None:
    root = _book(
        view=(
            _deps(_instance("Sum"), _instance("Avg"))
            + "<filter class='categorical' column='[federated.x].[:Measure Names]'>"
            "<groupfilter function='member' level='[:Measure Names]' "
            "member='&quot;[federated.x].[sum:Amount:qk]&quot;' /></filter>"
        ),
        table=_panes(_MULTIPLE_TEXT),
    )
    assert _measure_values(root, _sheet_1(root)) == [("federated.x", "[sum:Amount:qk]")]
    label = _instance_label(
        root, "federated.x", "[sum:Amount:qk]", _instance_columns(root)
    )
    assert label == "SUM(Amount)"
    assert _uses(root) == [("use", "sheet", "Sheet 1", "Measure Values (sum)")]


def test_measure_values_without_filter_are_the_unused_measures() -> None:
    root = _book(
        view=(
            _deps(
                *(_instance(d) for d in ("Sum", "Avg", "Min", "Max", "Median", "Cnt")),
                _REGION_INSTANCE,
            )
            + "<filter class='quantitative' column='[federated.x].[min:Amount:qk]' "
            "included-values='in-range' />"
            "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
            "using='[federated.x].[max:Amount:qk]' />"
        ),
        table=(
            _panes(
                _MULTIPLE_TEXT, "<color column='[federated.x].[median:Amount:qk]' />"
            )
            + "<rows>[federated.x].[avg:Amount:qk]</rows>"
        ),
    )
    assert _measure_values(root, _sheet_1(root)) == [
        ("federated.x", "[sum:Amount:qk]"),
        ("federated.x", "[cnt:Amount:qk]"),
    ]


@pytest.mark.parametrize(
    ("view", "encoding"),
    [
        (
            "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
            "using='[federated.x].[sum:Amount:qk]' />",
            "",
        ),
        (
            "<filter class='quantitative' column='[federated.x].[sum:Amount:qk]' "
            "included-values='in-range' />",
            "",
        ),
        ("", "<color column='[federated.x].[sum:Amount:qk]' />"),
    ],
    ids=["sort", "range_filter", "colour"],
)
def test_measure_values_keep_a_measure_the_sheet_also_uses(
    view: str, encoding: str
) -> None:
    root = _book(
        view=(
            _deps(
                _column("Amount"),
                _column("Region", "string", "dimension", "nominal"),
                _instance("Sum"),
                _REGION_INSTANCE,
            )
            + view
        ),
        table=_panes(_MULTIPLE_TEXT, encoding),
    )
    assert _measure_values(root, _sheet_1(root)) == [("federated.x", "[sum:Amount:qk]")]
    assert ("use", "sheet", "Sheet 1", "Measure Values (sum)") in _uses(root)


@pytest.mark.parametrize(
    "view",
    [
        _deps(_column("Amount"), _instance("Sum"), _instance("Avg"), _REGION_INSTANCE)
        + "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
        "using='[federated.x].[avg:Amount:qk]' />",
        _deps(
            _column("Amount"),
            _instance("Sum"),
            _column("Order Date", "date", "dimension", "ordinal"),
            _instance("None", "Order Date"),
        )
        + "<filter class='quantitative' column='[federated.x].[none:Order Date:qk]' "
        "included-values='in-range' />",
    ],
    ids=["sorted_by_the_average", "continuous_date_filter"],
)
def test_measure_values_add_no_other_instance(view: str) -> None:
    root = _book(view=view, table=_panes(_MULTIPLE_TEXT))
    assert _measure_values(root, _sheet_1(root)) == [("federated.x", "[sum:Amount:qk]")]


_USR_INSTANCE = (
    "<column-instance column='[Amount]' derivation='User' "
    "name='[usr:Amount:qk]' pivot='key' type='quantitative' />"
)


@pytest.mark.parametrize(
    ("kept", "expected"),
    [(_instance("Sum"), "[sum:Amount:qk]"), (_USR_INSTANCE, "[usr:Amount:qk]")],
    ids=["sum", "usr"],
)
def test_measure_values_keep_the_sum_or_usr_instance_of_a_used_measure(
    kept: str, expected: str
) -> None:
    root = _book(
        view=(
            _deps(_column("Amount"), _instance("Avg"), kept, _REGION_INSTANCE)
            + "<computed-sort column='[federated.x].[none:Region:nk]' direction='DESC' "
            f"using='[federated.x].{expected}' />"
        ),
        table=_panes(_MULTIPLE_TEXT) + "<rows>[federated.x].[avg:Amount:qk]</rows>",
    )
    assert _measure_values(root, _sheet_1(root)) == [("federated.x", expected)]


def test_measure_values_of_the_sample(tmp_path: Path) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    _edit(path, ("version='18.1'", "version='26.3'"))
    root = etree.fromstring(read_twb(path))
    labels = [
        _instance_label(root, ds_name, instance, _instance_columns(root))
        for ds_name, instance in _measure_values(root, _sheet_1(root))
    ]
    assert labels == ["row count", "SUM(Amount)"]
    ds = _ds(root, "federated.07fu49913oy1311csguh715cu05l")
    amount = next(f.elem for f in _all_fields(ds) if f.name == "[Amount]")
    assert _find_uses(root, ds, amount) != []


def test_sheet_without_multiple_values_has_no_measure_values() -> None:
    root = _book(
        view=_deps(_instance("Sum")), table="<rows>[federated.x].[Amount]</rows>"
    )
    assert _measure_values(root, _sheet_1(root)) == []
