"""Read a CSV file and build a new workbook package from it."""

import copy
import csv
import io
import math
import re
import secrets
import string
import zipfile
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import _escape_name
from tableau_local_mcp.twb_writer import xml_parser
from tableau_local_mcp.xml_helpers import _field_column

# The sample workbook's structure, its extract included, without its thumbnails. Version
# 18.1 with these manifest entries and this source-build is the only combination known to
# open in Tableau. The values that change per workbook are set by _build_workbook.
_TEMPLATE = """<?xml version='1.0' encoding='utf-8' ?>

<!-- build 20263.26.1214.1327                               -->
<workbook original-version='18.1' source-build='2026.3.3 (20263.26.1214.1327)' source-platform='mac' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <AnimationOnByDefault />
    <MarkAnimation />
    <ObjectModelEncapsulateLegacy />
    <ObjectModelExtractV2 />
    <ObjectModelTableType />
    <SchemaViewerObjectModel />
    <SheetIdentifierTracking />
    <VConnDownstreamExtractsWithWarnings />
    <WindowsPersistSimpleIdentifiers />
  </document-format-change-manifest>
  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
    <datasource inline='true' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection>
            <connection class='textscan' directory='Data' password='' server='' />
          </named-connection>
        </named-connections>
        <relation type='table'>
          <columns character-set='UTF-8' header='yes' locale='en' />
        </relation>
        <metadata-records>
          <metadata-record class='capability'>
            <remote-name />
            <remote-type>0</remote-type>
            <parent-name />
            <remote-alias />
            <aggregation>Count</aggregation>
            <contains-null>true</contains-null>
            <attributes>
              <attribute datatype='string' name='character-set'>&quot;UTF-8&quot;</attribute>
              <attribute datatype='string' name='collation'>&quot;en_GB&quot;</attribute>
              <attribute datatype='string' name='currency'>&quot;¤&quot;</attribute>
              <attribute datatype='string' name='field-delimiter' />
              <attribute datatype='string' name='header-row'>&quot;true&quot;</attribute>
              <attribute datatype='string' name='locale'>&quot;en&quot;</attribute>
              <attribute datatype='string' name='single-char'>&quot;&quot;</attribute>
            </attributes>
          </metadata-record>
        </metadata-records>
      </connection>
      <aliases enabled='yes' />
      <column datatype='table' role='measure' type='quantitative' />
      <extract count='-1' enabled='true' object-id='' units='records' user-specific='false'>
        <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname='' default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' update-time='' username='tableau_internal_user'>
          <relation name='Extract' table='[Extract].[Extract]' type='table' />
          <metadata-records />
        </connection>
      </extract>
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <semantic-values>
        <semantic-value key='[Country].[Name]' value='&quot;United States&quot;' />
      </semantic-values>
      <date-options start-of-week='monday' />
      <object-graph>
        <objects>
          <object>
            <properties context='' />
            <properties context='extract'>
              <relation name='Extract' table='[Extract].[Extract]' type='table' />
            </properties>
          </object>
        </objects>
      </object-graph>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources />
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows />
        <cols />
      </table>
      <simple-id />
    </worksheet>
  </worksheets>
  <windows source-height='30'>
    <window class='worksheet' maximized='true' name='Sheet 1'>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
            <card type='measures' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <simple-id />
    </window>
  </windows>
</workbook>
"""

# Per datatype: the remote type and default aggregation of the sample's metadata records.
_RECORD_VALUES = {
    "date": ("133", "Year"),
    "string": ("129", "Count"),
    "real": ("5", "Sum"),
}
_ID_CHARACTERS = string.digits + string.ascii_lowercase

_SEPARATORS = (",", ";", "\t", "|")
# ASCII digits only, so values written with other digits stay text.
_REAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# A value of digits and number or date punctuation that fits neither pattern above.
_NUMBER_OR_DATE_LIKE = re.compile(r"[0-9\s.,:/'+\-]*[0-9][0-9\s.,:/'+\-]*")
# An integer; a text column of only these has leading zeros, such as postcodes.
_INTEGER = re.compile(r"-?[0-9]+")


def _separator(text: str) -> str:
    """Return the separator that splits the first record into the most fields.

    The record is parsed as CSV, so a separator inside quotes doesn't count. On a tie or a
    single column, the comma.
    """
    counts = {
        sep: len(next(csv.reader(io.StringIO(text, newline=""), delimiter=sep), []))
        for sep in _SEPARATORS
    }
    most = max(counts.values())
    best = [sep for sep, count in counts.items() if count == most]
    return best[0] if most > 1 and len(best) == 1 else ","


def _is_xml_char(char: str) -> bool:
    """Return whether XML 1.0 can hold the character; lxml refuses the others."""
    code = ord(char)
    return (
        char in "\t\n\r"
        or 0x20 <= code <= 0xD7FF
        or 0xE000 <= code <= 0xFFFD
        or code >= 0x10000
    )


def _check_column_name(given: str, number: int, name: str) -> None:
    """Refuse a column name the workbook can't hold or the other tools can't find.

    Raises:
        ToolFailure: If the name is empty, holds a character XML can't hold, or starts
            or ends with whitespace, which the tools' inputs strip.
    """
    if not name.strip():
        raise ToolFailure(
            f"'{given}' has an empty column name in column {number}: "
            "every column of the first row needs a name"
        )
    if not all(_is_xml_char(char) for char in name):
        raise ToolFailure(
            f"'{given}' has the column name {name!r} in column {number} with a character "
            "a workbook can't hold, such as a control character: remove it from the "
            "first row"
        )
    if name != name.strip():
        raise ToolFailure(
            f"'{given}' has the column name '{name}' in column {number} with spaces at "
            "the start or end: remove them from the first row"
        )


# Tableau's inner name of a CSV header: brackets become parentheses, and each line-break
# or tab character becomes `_`.
_INNER_NAME = str.maketrans({"[": "(", "]": ")", "\r": "_", "\n": "_", "\t": "_"})


def _inner_name(header: str) -> str:
    """Return the name Tableau gives a CSV header inside the workbook and the extract.

    Tableau asks the workbook's CSV connection and the extract for the column by this
    name, not by the header as written.
    """
    return header.translate(_INNER_NAME)


def _read_csv(given: str, data: bytes) -> tuple[str, list[str], list[list[str]]]:
    """Decode and parse a CSV file's bytes into its separator, header and data rows.

    `given` is the path as the caller wrote it; every refusal names it.

    Returns:
        The separator, the header row and the data rows; blank lines are skipped.

    Raises:
        ToolFailure: If the bytes are not UTF-8 or not readable as CSV, or the header row
            is missing or has a name refused by `_check_column_name`, or two names have
            the same inner name (`_inner_name`), ignoring letter case.
    """
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ToolFailure(
            f"'{given}' is not UTF-8: save the CSV file as UTF-8 and try again"
        ) from None
    try:
        separator = _separator(text)
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=separator))
    except csv.Error as exc:
        raise ToolFailure(f"Could not read '{given}' as CSV: {exc}") from None
    if not rows or not rows[0]:
        raise ToolFailure(
            f"'{given}' has no header row: the first row must hold the column names"
        )
    header = rows[0]
    seen: dict[str, str] = {}
    for number, name in enumerate(header, start=1):
        _check_column_name(given, number, name)
        # Tableau's inner names must differ too, and field lookups fall back to ignoring
        # letter case, so names equal in either way would clash.
        key = _inner_name(name).lower()
        if key in seen:
            raise ToolFailure(
                f"'{given}' has the duplicate column names '{seen[key]}' and "
                f"'{name}': column names must be unique, ignoring letter case"
            )
        seen[key] = name
    # csv.reader gives an empty list for a blank line; it holds no data row.
    return separator, header, [row for row in rows[1:] if row]


def _is_date(value: str) -> bool:
    """Return whether a `YYYY-MM-DD` value is a real calendar date."""
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _column_types(
    header: list[str], rows: list[list[str]]
) -> tuple[list[str], list[str]]:
    """Return one datatype per column and the columns whose format isn't recognised.

    A column is `date` or `real` only if every non-empty value fits; otherwise `string`.
    A number too large for a float, which would become `inf`, keeps the column `string`:
    the extract can't hold it. A missing cell of a short row counts as empty; extra cells
    are ignored. A text column is named as unrecognised when all its values look like
    numbers or dates, unless all are integers: then leading zeros keep it text on purpose.
    """
    types: list[str] = []
    unrecognised: list[str] = []
    for i, name in enumerate(header):
        values = [row[i] if i < len(row) else "" for row in rows]
        filled = [v for v in values if v.strip()]
        if filled and all(_DATE.fullmatch(v) and _is_date(v) for v in filled):
            types.append("date")
        elif filled and all(
            _REAL.fullmatch(v) and math.isfinite(float(v)) for v in filled
        ):
            types.append("real")
        else:
            types.append("string")
            if (
                filled
                and all(_NUMBER_OR_DATE_LIKE.fullmatch(v) for v in filled)
                and not all(_INTEGER.fullmatch(v) for v in filled)
            ):
                unrecognised.append(name)
    return types, unrecognised


def _typed_value(datatype: str, cell: str) -> str | float | date | None:
    """Return one cell as the extract stores it in a column of `datatype`."""
    if cell == "" or (datatype != "string" and not cell.strip()):
        return None
    if datatype == "date":
        return date.fromisoformat(cell)
    if datatype == "real":
        return float(cell)
    return cell


def _typed_rows(
    types: list[str], rows: list[list[str]]
) -> list[tuple[str | float | date | None, ...]]:
    """Return each row with one value per column, as the extract stores it.

    Empty and missing cells are null in every column; cells of only spaces are null in
    `date` and `real` columns and kept as they are in `string` columns. Extra cells are
    dropped.
    """
    return [
        tuple(
            _typed_value(datatype, row[i] if i < len(row) else "")
            for i, datatype in enumerate(types)
        )
        for row in rows
    ]


def _package_name(csv_path: str) -> str:
    """Return the CSV file's name inside the package.

    Every character of the stem except letters, digits, space, `_` and `-` becomes `_`.
    """
    stem = Path(csv_path).stem
    safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in stem)
    return f"{safe}.csv"


def _new_id() -> str:
    """Return a random id of 28 digits and lower-case letters, the form of Tableau's ids."""
    return "".join(secrets.choice(_ID_CHARACTERS) for _ in range(28))


def _sub(parent: etree._Element, tag: str, text: str) -> None:
    """Append a child element holding `text` to `parent`."""
    etree.SubElement(parent, tag).text = text


def _column_record(
    parent: etree._Element,
    name: str,
    datatype: str,
    ordinal: int,
    package_name: str,
    object_id: str,
) -> None:
    """Append the connection's metadata record of one CSV column to `parent`."""
    remote_type, aggregation = _RECORD_VALUES[datatype]
    record = etree.SubElement(parent, "metadata-record", {"class": "column"})
    _sub(record, "remote-name", name)
    _sub(record, "remote-type", remote_type)
    _sub(record, "local-name", _escape_name(name))
    _sub(record, "parent-name", f"[{package_name}]")
    _sub(record, "remote-alias", name)
    _sub(record, "ordinal", str(ordinal))
    _sub(record, "local-type", datatype)
    _sub(record, "aggregation", aggregation)
    _sub(record, "contains-null", "true")
    if datatype == "string":
        etree.SubElement(record, "collation", {"flag": "0", "name": "LEN_RGB"})
    _sub(record, "object-id", f"[{object_id}]")


def _one(root: etree._Element, path: str) -> etree._Element:
    """Return the template's element at `path`.

    Raises:
        ValueError: If the template has no such element.
    """
    found = root.find(path)
    if found is None:
        raise ValueError(f"The workbook template has no {path}")
    return found


def _extract_entry(package_name: str) -> str:
    """Return the extract's entry in the package: `Data/Extracts/<stem>.hyper`."""
    return f"Data/Extracts/{package_name.removesuffix('.csv')}.hyper"


def _update_time(moment: datetime) -> str:
    """Return `moment` as `MM/DD/YYYY hh:mm:ss AM/PM`.

    `%p` would follow the system's language; AM and PM are added by hand, so they are
    English on every system.
    """
    return moment.strftime("%m/%d/%Y %I:%M:%S ") + ("AM" if moment.hour < 12 else "PM")


def _extract_records(
    parent: etree._Element,
    csv_records: list[etree._Element],
    package_name: str,
    counts: list[int],
) -> None:
    """Append the extract's metadata record of each column to `parent`.

    Each is a copy of the column's CSV record, with the parent `[Extract]`, the family
    after the ordinal and the approximate count of distinct values after the aggregation.
    """
    for csv_record, count in zip(csv_records, counts, strict=True):
        record = copy.deepcopy(csv_record)
        _one(record, "parent-name").text = "[Extract]"
        family = etree.Element("family")
        family.text = package_name
        _one(record, "ordinal").addnext(family)
        approx = etree.Element("approx-count")
        approx.text = str(count)
        _one(record, "aggregation").addnext(approx)
        parent.append(record)


def _build_workbook(
    caption: str,
    package_name: str,
    header: list[str],
    types: list[str],
    separator: str,
    counts: list[int],
    created: datetime,
) -> etree._ElementTree:
    """Build the tree of a new workbook with one datasource on the packed CSV file.

    The datasource reads the extract `_extract_entry(package_name)`; the CSV file stays
    its live connection.

    Args:
        caption: The datasource's caption.
        package_name: The CSV file's name inside the package, under `Data/`.
        header: The column names as in the CSV file. The workbook uses their inner
            names (`_inner_name`), plus a caption column with the name as written
            where it differs.
        types: The datatype of each column: `date`, `real` or `string`.
        separator: The CSV file's field separator.
        counts: The number of distinct non-null values of each column.
        created: The moment the extract was made, in local time.

    Returns:
        A new tree; nothing is written to disk.
    """
    tree = etree.parse(io.BytesIO(_TEMPLATE.encode("utf-8")), xml_parser())
    root = tree.getroot()
    ds_name, conn_name = f"federated.{_new_id()}", f"textscan.{_new_id()}"
    object_id = f"{package_name}_{uuid4().hex.upper()}"
    stem = package_name.removesuffix(".csv")
    ds = _one(root, "datasources/datasource")
    ds.set("caption", caption)
    ds.set("name", ds_name)
    named = _one(ds, "connection/named-connections/named-connection")
    named.set("caption", caption)
    named.set("name", conn_name)
    _one(named, "connection").set("filename", package_name)
    relation = _one(ds, "connection/relation")
    relation.set("connection", conn_name)
    relation.set("name", package_name)
    relation.set("table", f"[{stem}#csv]")
    columns = _one(relation, "columns")
    columns.set("separator", separator)
    records = _one(ds, "connection/metadata-records")
    capability = _one(records, "metadata-record")
    _one(capability, "parent-name").text = f"[{package_name}]"
    _one(
        capability, "attributes/attribute[@name='field-delimiter']"
    ).text = f'"{separator}"'
    table = _one(ds, "column")
    table.set("caption", package_name)
    table.set("name", f"[__tableau_internal_object_id__].[{object_id}]")
    obj = _one(ds, "object-graph/objects/object")
    obj.set("caption", package_name)
    obj.set("id", object_id)
    for simple_id in root.iter("simple-id"):
        simple_id.set("uuid", "{" + str(uuid4()).upper() + "}")
    for ordinal, (shown, datatype) in enumerate(zip(header, types, strict=True)):
        name = _inner_name(shown)
        raw = etree.SubElement(
            columns,
            "column",
            {"datatype": datatype, "name": name, "ordinal": str(ordinal)},
        )
        _column_record(records, name, datatype, ordinal, package_name, object_id)
        if name != shown:
            # The caption shows the header as written in place of the inner name.
            field = _field_column(raw)
            field.set("caption", shown)
            table.addprevious(field)
    _one(obj, "properties[@context='']").append(copy.deepcopy(relation))
    extract = _one(ds, "extract/connection")
    extract.set("dbname", _extract_entry(package_name))
    extract.set("update-time", _update_time(created))
    _extract_records(
        _one(extract, "metadata-records"),
        records.findall("metadata-record[@class='column']"),
        package_name,
        counts,
    )
    return tree


def _package_bytes(entries: list[tuple[str, bytes]]) -> bytes:
    """Return the bytes of a `.twbx` holding the entries in the given order."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()
