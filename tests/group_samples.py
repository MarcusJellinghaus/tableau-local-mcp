"""A workbook that names the labels of a group in every place a value can stand.

``Devices`` groups Product into ``Devices`` and ``Toys`` with Tableau's ``Other``.
``Sector`` groups ``Devices``, and ``Size`` groups ``Sector``. With it, the helpers
that change such a group and read the result.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree
from schema_cases.schema_case import BASE_TWB
from set_samples import cached, set_group, union_filter, with_sales

from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools import groups_bins

Run = Callable[..., str]
Write = Callable[[str], Path]
Errors = Callable[[Path], list[str]]

_COLUMN = "role='dimension' type='nominal'"

PRODUCT = f"<column caption='Product' datatype='string' name='[Product]' {_COLUMN} />"


def group_column(caption: str, source: str, body: str, more: str = "") -> str:
    """Return a group column on ``source`` with the bins ``body``."""
    default = "default='&quot;Other&quot;' " if caption == "Devices" else ""
    return (
        f"<column caption='{caption}' datatype='string' name='[{caption}]' {_COLUMN}>"
        f"<calculation class='categorical-bin' column='[{source}]' {default}"
        f"new-bin='true'>{body}</calculation>{more}</column>"
    )


def group_bin(label: str, *values: str) -> str:
    """Return the bin of a group."""
    kids = "".join(f"<value>&quot;{v}&quot;</value>" for v in values)
    return f"<bin value='&quot;{label}&quot;'>{kids}</bin>"


DEVICES = group_column(
    "Devices",
    "Product",
    group_bin("Gadgets", "Gizmo", "Widget") + group_bin("Toys", "Kite"),
    "<aliases><alias key='&quot;Gadgets&quot;' value='Geräte' /></aliases>",
)
SECTOR = group_column(
    "Sector",
    "Devices",
    group_bin("Tech", "Gadgets") + group_bin("Leisure", "Toys", "Other"),
)
SIZE = group_column(
    "Size", "Sector", group_bin("Big", "Tech") + group_bin("Small", "Leisure")
)

_REF = "[federated.sales].[Devices]"


def member(label: str, level: str = "[Devices]") -> str:
    """Return the member groupfilter of a label."""
    return (
        f"<groupfilter function='member' level='{level}' "
        f"member='&quot;{label}&quot;' />"
    )


def union(*labels: str) -> str:
    """Return a union of member groupfilters on the group."""
    return union_filter(*(f'"{label}"' for label in labels), level="[Devices]")


def excluding(excluded: str) -> str:
    """Return an except filter: every value of the group but ``excluded``."""
    return (
        "<groupfilter function='except' user:ui-domain='database' "
        "user:ui-enumeration='inclusive' user:ui-marker='enumerate'>"
        "<groupfilter function='level-members' level='[Devices]' />"
        f"{excluded}</groupfilter>"
    )


def categorical(groupfilter: str, more: str = "", column: str = _REF) -> str:
    """Return a categorical filter on the group."""
    return f"<filter class='categorical' column='{column}'{more}>{groupfilter}</filter>"


COLOURS = (
    "<style-rule element='mark'><encoding attr='color' field='[federated.sales]."
    "[none:Devices:nk]' type='palette'>"
    "<map to='#4e79a7'><bucket>&quot;Gadgets&quot;</bucket></map>"
    "<map to='#f28e2b'><bucket>&quot;Toys&quot;</bucket></map>"
    "</encoding></style-rule>"
)
SORT = (
    f"<manual-sort column='{_REF}' direction='ASC'><dictionary>"
    "<bucket>&quot;Gadgets&quot;</bucket><bucket>&quot;Toys&quot;</bucket>"
    "</dictionary></manual-sort>"
)
SHARED = (
    "<shared-views><shared-view name='federated.sales'>"
    f"{categorical(union('Gadgets', 'Toys'))}</shared-view></shared-views>"
)
CALC = (
    "<column caption='Is Gadget' datatype='boolean' name='[Calculation_2]' "
    "role='dimension' type='nominal'><calculation class='tableau' "
    "formula='[Devices] = &quot;Gadgets&quot;' /></column>"
)


def _after(twb: str, marker: str, xml: str) -> str:
    assert marker in twb
    return twb.replace(marker, f"{marker}{xml}", 1)


def _before(twb: str, marker: str, xml: str) -> str:
    assert marker in twb
    return twb.replace(marker, f"{xml}{marker}", 1)


def grouped(
    *,
    columns: tuple[str, ...] = (DEVICES, SECTOR, SIZE),
    sets: tuple[str, ...] = (set_group("S", union("Gadgets", "Toys")),),
    datasource_filter: str = "",
    sheet_filters: str = "",
    sort: str = "",
    colours: str = "",
    shared: str = "",
    copies: tuple[str, ...] = (),
) -> str:
    """Return the workbook text: ``BASE_TWB`` with the groups and their uses."""
    twb = with_sales(PRODUCT, *columns, *sets, datasource_filter, twb=BASE_TWB)
    if shared:
        twb = _before(twb, "  <worksheets>", f"{shared}\n")
    deps_end = "          </datasource-dependencies>\n"
    twb = _before(twb, deps_end, "".join(copies))
    twb = _after(twb, deps_end, sheet_filters + sort)
    if colours:
        twb = twb.replace("<style />", f"<style>{colours}</style>", 1)
    return twb


def used_group(**parts: Any) -> str:
    """The group used on Sheet 1 as filter, sort and colour, with copies."""
    defaults: dict[str, Any] = {
        "sheet_filters": categorical(union("Gadgets", "Toys")),
        "sort": SORT,
        "colours": COLOURS,
        "copies": (DEVICES, SECTOR, SIZE),
    }
    return grouped(**{**defaults, **parts})


def change_group(run_tool: Run, path: Path, **args: Any) -> str:
    """Call ``modify_group``, on ``Devices`` unless ``field_name`` is given."""
    return run_tool(
        groups_bins.modify_group,
        groups_bins.ModifyGroupInput,
        file_path=str(path),
        **{"field_name": "Devices", **args},
    )


def assert_valid(path: Path, schema_errors: Errors) -> None:
    """Assert that the schema and the checker accept the cached workbook."""
    assert schema_errors(path) == []
    assert [f.text for f in check_root(cached(path).getroot())] == []


def xml_text(elem: etree._Element) -> str:
    """Return the XML of an element without any whitespace."""
    return "".join(etree.tostring(elem, encoding="unicode").split())


def columns_of(path: Path, name: str) -> list[etree._Element]:
    """The datasource column of a group, then its copies."""
    found = cached(path).getroot().xpath(f"//column[@name='[{name}]'][calculation]")
    assert isinstance(found, list)
    return [c for c in found if isinstance(c, etree._Element)]


def assert_copies_equal(path: Path, name: str) -> None:
    """Assert that every copy of a group has its calculation and aliases."""
    first, *copies = columns_of(path, name)
    assert copies
    for copy in copies:
        for tag in ("calculation", "aliases"):
            mine, theirs = first.find(tag), copy.find(tag)
            assert (mine is None) == (theirs is None)
            if mine is not None and theirs is not None:
                assert xml_text(mine) == xml_text(theirs)


def bins_of(path: Path, name: str) -> dict[str, list[str]]:
    """Return {label: members} of a group."""
    return {
        b.get("value", "").strip('"'): [(v.text or "").strip('"') for v in b]
        for b in columns_of(path, name)[0].iterfind("calculation/bin")
    }


def members_of(path: Path, xpath: str) -> list[str]:
    """Return the members of the groupfilters under ``xpath``."""
    return [
        gf.get("member", "").strip('"')
        for gf in cached(path).getroot().iterfind(f"{xpath}//groupfilter[@member]")
    ]


def buckets_of(path: Path, xpath: str) -> list[str]:
    """Return the values of the buckets at ``xpath``."""
    return [(b.text or "").strip('"') for b in cached(path).getroot().iterfind(xpath)]
