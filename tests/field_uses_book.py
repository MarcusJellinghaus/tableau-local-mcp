"""A small workbook and the direct uses of one of its fields, for the field use tests."""

from lxml import etree

from tableau_local_mcp.field_reading import _all_fields
from tableau_local_mcp.field_uses import _find_uses


def _ds(root: etree._Element, name: str) -> etree._Element:
    found = root.find(f"./datasources/datasource[@name='{name}']")
    assert found is not None, name
    return found


def _book(
    *,
    ds: str = "",
    view: str = "",
    table: str = "",
    top: str = "",
    sheets: str = "",
    sheet_ds: tuple[str, ...] = ("federated.x",),
) -> etree._Element:
    listed = "".join(f"<datasource name='{name}' />" for name in sheet_ds)
    xml = f"""
<workbook xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters'>
      <column caption='Rate' datatype='real' name='[Parameter 1]' role='measure'
              type='quantitative' value='0.19' />
    </datasource>
    <datasource caption='Sales' name='federated.x'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column datatype='string' name='[Region]' role='dimension' type='nominal' />
      {ds}
    </datasource>
    <datasource caption='Plan' name='federated.y'>
      <column datatype='real' name='[Amount]' role='measure' type='quantitative' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view><datasources>{listed}</datasources>{view}</view>
        {table}
      </table>
    </worksheet>
    {sheets}
  </worksheets>
  {top}
</workbook>
"""
    return etree.fromstring(xml.encode("utf-8"))


def _uses(
    root: etree._Element,
    name: str = "[Amount]",
    ds_name: str = "federated.x",
    tag: str | None = None,
) -> list[tuple[str, str, str, str]]:
    ds = _ds(root, ds_name)
    elem = next(
        f.elem
        for f in _all_fields(ds)
        if f.name == name and (tag is None or f.elem.tag == tag)
    )
    return [
        (u.role, u.kind, u.name, u.place)
        for u in _find_uses(root, ds, elem)
        if u.direct
    ]
