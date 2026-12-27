"""Run every check on a parsed tree or on a file."""

from pathlib import Path

from lxml import etree

from .findings import Finding
from .read import clean_fcp, read_package
from .references import (
    action_findings,
    datasource_filter_findings,
    fields_by_datasource,
    formula_findings,
    set_findings,
    sheet_findings,
)
from .structure import manifest_findings, name_findings, schema_findings, zone_findings


def check_root(root: etree._Element) -> list[Finding]:
    """Run every check on a copy of a workbook tree with its `_.fcp.` names cleaned.

    The tree itself is not changed: the MCP tool passes its cached tree.

    Returns:
        All findings, in order; equal findings are kept.
    """
    root = clean_fcp(root)
    fields = fields_by_datasource(root)
    return [
        *schema_findings(root),
        *name_findings(root),
        *sheet_findings(root, fields),
        *formula_findings(root, fields),
        *datasource_filter_findings(root, fields),
        *set_findings(root, fields),
        *zone_findings(root, fields),
        *action_findings(root, fields),
        *manifest_findings(root),
    ]


def check_file(path: Path) -> list[Finding]:
    """Run every check on a .twb or .twbx; an OSError from opening the file propagates.

    Returns:
        The findings about the file, then those in its tree; empty when there are none.
    """
    root, _, found = read_package(path)
    return found if root is None else found + check_root(root)
