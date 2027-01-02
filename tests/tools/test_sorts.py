"""Tests for the tools that add and remove worksheet sorts."""

import asyncio
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.checks.package import package_changes
from tableau_local_mcp.checks.run import check_file
from tableau_local_mcp.tools import sorts, workbook, worksheet_shelves
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook
from tableau_local_mcp.xml_order import _SORT_TAGS

_DS = "federated.region_data"

_COLUMNS = """
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Sales Target' datatype='real' name='[Sales Target]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
"""


def _twb(view_children: str) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>{_COLUMNS}    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
{view_children}
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _view(path: Path) -> etree._Element:
    view = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find(".//worksheet//view")
    )
    assert view is not None
    return view


def _sort_elems(path: Path) -> list[etree._Element]:
    return [child for child in _view(path) if child.tag in _SORT_TAGS]


def _add(run_tool: Callable[..., str], path: Path, **fields: object) -> str:
    args: dict[str, object] = {
        "file_path": str(path),
        "worksheet_name": "Sheet 1",
        "field_name": "Region",
    }
    args.update(fields)
    return run_tool(sorts.add_sort, sorts.AddSortInput, **args)


def _remove(run_tool: Callable[..., str], path: Path, field: str | None) -> str:
    return run_tool(
        sorts.remove_sort,
        sorts.RemoveSortInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
        remove_all=field is None,
    )


# --- add_sort -------------------------------------------------------


def test_add_natural_sort(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    _add(run_tool, path, direction="ASC")

    (elem,) = _sort_elems(path)
    assert elem.tag == "natural-sort"
    assert elem.get("column") == f"[{_DS}].[none:Region:nk]"
    assert elem.get("direction") == "ASC"


@pytest.mark.parametrize(
    ("aggregation", "prefix"),
    [("sum", "sum"), ("avg", "avg"), ("min", "min"), ("max", "max"), ("count", "cnt")],
)
def test_add_field_sort(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    aggregation: str,
    prefix: str,
) -> None:
    path = write_twb(_twb(""))
    _add(
        run_tool,
        path,
        sort_type="field",
        sort_by_field="Sales",
        sort_aggregation=aggregation,
    )

    (elem,) = _sort_elems(path)
    assert elem.tag == "computed-sort"
    assert elem.get("column") == f"[{_DS}].[none:Region:nk]"
    assert elem.get("direction") == "DESC"
    assert elem.get("using") == f"[{_DS}].[{prefix}:Sales:qk]"
    assert len(elem.attrib) == 3


def test_add_field_sort_unknown_aggregation_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))

    with pytest.raises(ToolFailure, match="^Unknown sort_aggregation 'median'"):
        _add(
            run_tool,
            path,
            sort_type="field",
            sort_by_field="Sales",
            sort_aggregation="median",
        )

    assert _sort_elems(path) == []


def test_add_manual_sort(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    _add(run_tool, path, sort_type="manual", manual_order=["b", "a", "c"])

    (elem,) = _sort_elems(path)
    assert elem.tag == "manual-sort"
    assert elem.get("column") == f"[{_DS}].[none:Region:nk]"
    (dictionary,) = list(elem)
    assert dictionary.tag == "dictionary"
    assert [(b.tag, b.text) for b in dictionary] == [
        ("bucket", '"b"'),
        ("bucket", '"a"'),
        ("bucket", '"c"'),
    ]


def test_add_computed_sort_replaces_natural_sort(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"          <natural-sort column='[{_DS}].[none:Region:nk]' direction='ASC' />\n"
            f"          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />"
        )
    )
    _add(run_tool, path, sort_type="field", sort_by_field="Sales")

    assert [(e.tag, e.get("column")) for e in _sort_elems(path)] == [
        ("natural-sort", f"[{_DS}].[none:Category:nk]"),
        ("computed-sort", f"[{_DS}].[none:Region:nk]"),
    ]


def test_add_sort_goes_before_aggregation(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb("          <aggregation value='true' />"))
    _add(run_tool, path)

    assert [child.tag for child in _view(path)] == [
        "datasources",
        "datasource-dependencies",
        "natural-sort",
        "aggregation",
    ]


def test_add_sort_adds_each_dependency_once(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    for _ in range(2):
        _add(run_tool, path, sort_type="field", sort_by_field="Sales")

    (deps,) = _view(path).findall("datasource-dependencies")
    assert deps.get("datasource") == _DS
    assert [(e.tag, e.get("name")) for e in deps] == [
        ("column", "[Region]"),
        ("column-instance", "[none:Region:nk]"),
        ("column", "[Sales]"),
        ("column-instance", "[sum:Sales:qk]"),
    ]
    assert len(_view(path).findall("datasources/datasource")) == 1


@pytest.mark.parametrize(
    ("field", "shelf", "ref"),
    [
        ("Order Date", "rows", "[federated.sales].[none:Order Date:ok]"),
        ("Profit Ratio", "cols", "[federated.sales].[usr:Calculation_1:qk]"),
    ],
    ids=["ordinal_date", "calculated_measure"],
)
def test_sort_column_is_the_shelf_ref(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field: str,
    shelf: str,
    ref: str,
) -> None:
    """The sort names the field as the shelf holds it, and its dependency matches."""
    path = write_twb(BASE_TWB)
    run_tool(
        worksheet_shelves.modify_shelves,
        worksheet_shelves.ModifyShelvesInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        **{{"rows": "rows", "cols": "columns"}[shelf]: [field]},
    )
    _add(run_tool, path, worksheet_name="Sheet 2", field_name=field)

    sheet = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("worksheets/worksheet[@name='Sheet 2']")
    )
    assert sheet is not None
    assert sheet.findtext(f"table/{shelf}") == ref
    (sort,) = sheet.findall("table/view/natural-sort")
    assert sort.get("column") == ref
    instance = "[" + ref.rsplit("].[", 1)[1]
    assert [
        ci.get("name")
        for ci in sheet.findall("table/view/datasource-dependencies/column-instance")
        if ci.get("name") == instance
    ] == [instance]


# --- the workbook's manifest -------------------------------------------------

_MANIFEST = "document-format-change-manifest"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


@pytest.mark.parametrize(
    "fields",
    [
        {"sort_type": "natural"},
        {"sort_type": "field", "sort_by_field": "Amount"},
        {"sort_type": "manual", "manual_order": ["b", "a"]},
    ],
    ids=["natural", "field", "manual"],
)
def test_sort_on_18_1_sample_declares_the_new_format(
    tmp_path: Path, run_tool: Callable[..., str], fields: dict[str, object]
) -> None:
    """Tableau opens the new sort elements in an 18.1 file only with SortTagCleanup."""
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    for _ in range(2):
        _add(run_tool, path, field_name="Product", **fields)

    manifest = _root(path).find(_MANIFEST)
    assert manifest is not None
    tags = [child.tag for child in manifest if isinstance(child.tag, str)]
    assert tags.count("SortTagCleanup") == 1
    assert tags == sorted(tags)

    reply = asyncio.run(
        workbook.save_workbook(
            workbook.SaveWorkbookInput(file_path=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply
    assert check_file(path) == []
    assert package_changes(path, SAMPLE) == []


def test_manifest_by_version_is_left_unchanged(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb("").replace(
            "<workbook version='18.1'>",
            "<workbook version='18.1'>\n  <document-format-change-manifest>"
            "<ManifestByVersion /></document-format-change-manifest>",
        )
    )
    manifest = etree.fromstring(path.read_bytes()).find(_MANIFEST)
    assert manifest is not None
    before = etree.tostring(manifest, with_tail=False)

    _add(run_tool, path)

    after = _root(path).find(_MANIFEST)
    assert after is not None
    assert etree.tostring(after, with_tail=False) == before


def test_workbook_without_manifest_gets_one(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(""))
    _add(run_tool, path)

    first = _root(path)[0]
    assert first.tag == _MANIFEST
    assert [child.tag for child in first] == ["SortTagCleanup"]


# --- old-format sorts ---------------------------------------------------------

_SHEET_2 = f"""    <worksheet name='Sheet 2'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <sort class='computed' column='[{_DS}].[none:Category:nk]' direction='ASC' />
        </view>
      </table>
    </worksheet>
  </worksheets>"""


def _with_sheet_2(twb: str) -> str:
    return twb.replace("  </worksheets>", _SHEET_2)


def _with_default_sorts(twb: str) -> str:
    return twb.replace(
        f"{_COLUMNS}    </datasource>",
        f"{_COLUMNS}      <default-sorts><sort class='natural' column='[Region]'"
        " direction='ASC' /></default-sorts>\n    </datasource>",
    )


def _with_manifest(twb: str, entry: str) -> str:
    return twb.replace(
        "<workbook version='18.1'>",
        f"<workbook version='18.1'>\n  <{_MANIFEST}><{entry} /></{_MANIFEST}>",
    )


@pytest.mark.parametrize(
    ("twb", "expected", "names_remove_tool"),
    [
        (_with_sheet_2(_twb("")), "'Sheet 2'", True),
        (
            _twb(
                f"          <sort class='natural' column='[{_DS}].[attr:Region:nk]'"
                " direction='ASC' />"
            ),
            "'Sheet 1'",
            True,
        ),
        (_with_default_sorts(_twb("")), "'Orders'", False),
    ],
    ids=["other_sheet", "same_field_other_derivation", "default_sorts"],
)
def test_old_sort_elsewhere_is_refused(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    twb: str,
    expected: str,
    names_remove_tool: bool,
) -> None:
    """Tableau opens one sort format per workbook, so a new sort can't join old ones."""
    path = write_twb(twb)
    before = etree.tostring(_parse_workbook(str(path)).getroot())

    with pytest.raises(ToolFailure) as excinfo:
        _add(run_tool, path)

    message = str(excinfo.value)
    assert message.startswith(
        "This workbook already has sorts in the old format, and Tableau opens only"
        " one format per workbook."
    ), message
    assert expected in message
    assert ("remove_sort" in message) is names_remove_tool
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize("entry", ["ManifestByVersion", "SortTagCleanup"])
def test_old_sort_elsewhere_with_declared_manifest_is_allowed(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], entry: str
) -> None:
    path = write_twb(_with_manifest(_with_sheet_2(_twb("")), entry))
    manifest = etree.fromstring(path.read_bytes()).find(_MANIFEST)
    assert manifest is not None
    before = etree.tostring(manifest, with_tail=False)

    reply = _add(run_tool, path)

    assert reply.startswith("Added"), reply
    after = _root(path).find(_MANIFEST)
    assert after is not None
    assert etree.tostring(after, with_tail=False) == before


def test_old_sort_on_the_same_column_is_replaced(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"          <sort class='natural' column='[{_DS}].[none:Region:nk]'"
            " direction='ASC' />"
        )
    )
    reply = _add(run_tool, path)

    assert reply.startswith("Replaced"), reply
    assert [e.tag for e in _sort_elems(path)] == ["natural-sort"]
    assert _root(path).find(f"{_MANIFEST}/SortTagCleanup") is not None


def test_sort_inside_table_calc_is_no_old_sort(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"""          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Sales]' derivation='User' name='[usr:Calc:qk]' pivot='key' type='quantitative'>
              <table-calc ordering-type='Field'>
                <sort column='[{_DS}].[none:Region:nk]' direction='ASC' />
              </table-calc>
            </column-instance>
          </datasource-dependencies>
          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />"""
        )
    )
    reply = _add(run_tool, path)

    assert reply.startswith("Added"), reply
    assert _root(path).find(f"{_MANIFEST}/SortTagCleanup") is not None


# --- remove_sort ----------------------------------------------------


_MIXED_SORTS = f"""
          <manual-sort column='[{_DS}].[none:Region:nk]' direction='ASC'>
            <dictionary><bucket>"East"</bucket></dictionary>
          </manual-sort>
          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />
          <shelf-sorts>
            <shelf-sort-v2 dimension-to-sort='[{_DS}].[none:Region:nk]' direction='DESC' is-on-innermost-dimension='true' measure-to-sort-by='[{_DS}].[sum:Sales:qk]' shelf='rows' />
          </shelf-sorts>
"""


def test_remove_manual_and_shelf_sort_by_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_MIXED_SORTS))
    reply = _remove(run_tool, path, "Region")

    assert reply.startswith("Removed 2 sorts from"), reply
    view = _view(path)
    assert [(e.tag, e.get("column")) for e in _sort_elems(path)] == [
        ("natural-sort", f"[{_DS}].[none:Category:nk]")
    ]
    assert view.find("shelf-sorts") is None


def test_remove_natural_sort_by_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_MIXED_SORTS))
    reply = _remove(run_tool, path, "Category")

    assert reply.startswith("Removed 1 sort from"), reply
    assert [e.tag for e in _sort_elems(path)] == ["manual-sort"]
    assert len(_view(path).findall("shelf-sorts/shelf-sort-v2")) == 1


def test_remove_does_not_touch_similar_names(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"          <computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC' using='[{_DS}].[sum:Sales:qk]' />\n"
            f"          <sort class='natural' column='[{_DS}].[sum:Sales Target:qk]' direction='ASC' />"
        )
    )
    with pytest.raises(
        ToolFailure, match=r"^No matching sorts found\. describe_workbook"
    ):
        _remove(run_tool, path, "Sales")

    assert len(_sort_elems(path)) == 2


def test_remove_from_worksheet_without_view_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb("").replace("<view>", "<!--").replace("</view>", "-->"))

    with pytest.raises(
        ToolFailure, match=r"^No matching sorts found\. describe_workbook"
    ):
        _remove(run_tool, path, None)


@pytest.mark.parametrize("remove", [False, True], ids=["add_sort", "remove_sort"])
def test_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str], remove: bool
) -> None:
    path = write_twb(_twb(""))

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Nope' not found\. Available: Sheet 1$"
    ):
        if remove:
            run_tool(
                sorts.remove_sort,
                sorts.RemoveSortInput,
                file_path=str(path),
                worksheet_name="Nope",
            )
        else:
            _add(run_tool, path, worksheet_name="Nope")


def test_remove_by_fully_qualified_reference(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_twb(_MIXED_SORTS))
    reply = _remove(run_tool, path, f"[{_DS}].[none:Category:nk]")

    assert reply.startswith("Removed 1 sort from"), reply
    assert [e.tag for e in _sort_elems(path)] == ["manual-sort"]


def test_remove_by_name_removes_quick_table_calc_sort(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"          <natural-sort column='[{_DS}].[pcto:sum:Sales:qk]' direction='ASC' />\n"
            f"          <natural-sort column='[{_DS}].[pcto:sum:Sales Target:qk]' direction='ASC' />"
        )
    )
    reply = _remove(run_tool, path, "Sales")

    assert reply.startswith("Removed 1 sort from"), reply
    assert [e.get("column") for e in _sort_elems(path)] == [
        f"[{_DS}].[pcto:sum:Sales Target:qk]"
    ]


def test_remove_all_keeps_sort_inside_table_calc(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(
        _twb(
            f"""          <datasource-dependencies datasource='{_DS}'>
            <column-instance column='[Sales]' derivation='User' name='[usr:Calc:qk]' pivot='key' type='quantitative'>
              <table-calc ordering-type='Field'>
                <sort column='[{_DS}].[none:Region:nk]' direction='ASC' />
              </table-calc>
            </column-instance>
          </datasource-dependencies>
          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />"""
        )
    )
    reply = _remove(run_tool, path, None)

    assert reply.startswith("Removed 1 sort from"), reply
    assert _sort_elems(path) == []
    assert len(_view(path).findall("datasource-dependencies//table-calc/sort")) == 1
