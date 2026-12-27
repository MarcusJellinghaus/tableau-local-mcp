"""The sample workbook and XML snippets that the checker's tests damage it with."""

import re
import zipfile
from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.checks.read import read_twb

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

FINGERPRINT_ID = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"  # dummy
_FINGERPRINT_ATTRIBUTES = (
    "author-id",
    "creator-author-id",
    "machine-id",
    "creator-machine-id",
    "license-type",
    "creator-license-type",
    "site-id",
    "creator-site-id",
)


def fingerprint(prefixed: bool = True) -> tuple[tuple[str, str], tuple[str, str]]:
    """Return the (old, new) replacements that put all 8 attributes and the manifest entry into the sample XML."""
    prefix = "_.fcp.WorkbookFingerprinting.true..." if prefixed else ""
    attributes = " ".join(
        f"{prefix}{name}='{FINGERPRINT_ID}'" for name in _FINGERPRINT_ATTRIBUTES
    )
    return (
        ("<workbook ", f"<workbook {attributes} "),
        (
            "<document-format-change-manifest>",
            f"<document-format-change-manifest>\n    <{prefix}WorkbookFingerprinting />",
        ),
    )


# damage(*(old, new)) -> the path of a damaged copy of the sample
Damage = Callable[..., Path]


def replace_once(text: str, old: str, new: str) -> str:
    """Replace the first old in text; old must be there."""
    assert old in text, f"{old!r} is not in the workbook"
    return text.replace(old, new, 1)


def write_sample(path: Path, xml: str) -> Path:
    """Write the sample to path with its .twb replaced."""
    with zipfile.ZipFile(SAMPLE) as old, zipfile.ZipFile(path, "w") as new:
        for name in old.namelist():
            new.writestr(name, xml if name.endswith(".twb") else old.read(name))
    return path


def sample_xml() -> str:
    """Return the XML of the sample's .twb."""
    return read_twb(SAMPLE).decode("utf-8")


# Both manifest entries that declare <simple-id>, and every <simple-id />
_UNDECLARED_IDS = (
    r"\s*<SheetIdentifierTracking />",
    r"\s*<WindowsPersistSimpleIdentifiers />",
    r"\s*<simple-id [^>]*/>",
)


def write_undeclared_sample(path: Path) -> Path:
    """Write the 18.1 sample without both id entries and without any <simple-id>."""
    xml = sample_xml()
    for pattern in _UNDECLARED_IDS:
        xml, count = re.subn(pattern, "", xml)
        assert count, f"{pattern!r} is not in the workbook"
    return write_sample(path, xml)
