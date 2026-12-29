"""Run every check on a parsed tree or on a file."""

from pathlib import Path

from lxml import etree

from .findings import Finding
from .package import data_file_findings
from .read import clean_fcp, read_package
from .references import (
    action_findings,
    datasource_filter_findings,
    field_form_findings,
    fields_by_datasource,
    formula_findings,
    set_findings,
    sheet_findings,
    tooltip_findings,
)
from .structure import (
    date_filter_findings,
    heatmap_findings,
    manifest_findings,
    name_findings,
    range_size_findings,
    schema_findings,
    simple_id_findings,
    zone_findings,
)


def check_root(root: etree._Element, entries: list[str] | None = None) -> list[Finding]:
    """Run every check on a copy of a workbook tree with its `_.fcp.` names cleaned.

    The tree itself is not changed: the MCP tool passes its cached tree. The data files
    are checked only against entries, the names in the package; None (a .twb) skips
    that check.

    Returns:
        All findings, in order; equal findings are kept.
    """
    root = clean_fcp(root)
    fields = fields_by_datasource(root)
    data_files = [] if entries is None else data_file_findings(root, entries)
    return [
        *schema_findings(root),
        *name_findings(root),
        *sheet_findings(root, fields),
        *field_form_findings(root),
        *tooltip_findings(root),
        *formula_findings(root, fields),
        *datasource_filter_findings(root, fields),
        *set_findings(root, fields),
        *zone_findings(root, fields),
        *action_findings(root, fields),
        *manifest_findings(root),
        *date_filter_findings(root),
        *simple_id_findings(root),
        *heatmap_findings(root),
        *range_size_findings(root),
        *data_files,
    ]


def check_file(path: Path) -> list[Finding]:
    """Run every check on a .twb or .twbx; an OSError from opening the file propagates.

    Returns:
        The findings about the file, then those in its tree; empty when there are none.
    """
    root, entries, found = read_package(path)
    return found if root is None else found + check_root(root, entries)
