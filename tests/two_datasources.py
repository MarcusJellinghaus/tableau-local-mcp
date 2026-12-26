"""A 26.3 workbook with two datasources, for references that name their datasource.

``Sales`` (``federated.a``) and ``Plan`` (``federated.b``) both have ``Amount``.
``Sheet 1`` uses Sales, ``Sheet 2`` uses Plan, and ``Blend`` has a field of each on
Rows. Dashboard ``Dash`` shows Sheet 1 and Sheet 2. Sales also has names that need care:
``Size [cm]`` (stored ``[Size [cm]]]``), ``Ratio: A.B``, the date ``Due [x]``, a field
``[Cost]`` captioned ``Unit Cost`` and a calculation captioned ``Cost``.
"""

_SHEET_TABLE = """
      <table>
        <view>
          <datasources>{datasources}
          </datasources>{dependencies}
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view><breakdown value='auto' /></view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>"""

_SALES_REF = "\n            <datasource caption='Sales' name='federated.a' />"
_PLAN_REF = "\n            <datasource caption='Plan' name='federated.b' />"

_SALES_DEPS = """
          <datasource-dependencies datasource='federated.a'>
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>"""

_PLAN_DEPS = """
          <datasource-dependencies datasource='federated.b'>
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
          </datasource-dependencies>"""

_SHEET_1 = _SHEET_TABLE.format(
    datasources=_SALES_REF,
    dependencies=_SALES_DEPS,
    rows="[federated.a].[sum:Amount:qk]",
    cols="[federated.a].[none:Region:nk]",
)
_SHEET_2 = _SHEET_TABLE.format(
    datasources=_PLAN_REF,
    dependencies=_PLAN_DEPS,
    rows="[federated.b].[sum:Amount:qk]",
    cols="",
)
_BLEND = _SHEET_TABLE.format(
    datasources=_SALES_REF + _PLAN_REF,
    dependencies=_SALES_DEPS + _PLAN_DEPS,
    rows="([federated.a].[sum:Amount:qk] / [federated.b].[sum:Amount:qk])",
    cols="[federated.a].[none:Region:nk]",
)


def _worksheet_window(name: str, number: int) -> str:
    return f"""
    <window class='worksheet' name='{name}'>
      <cards>
        <edge name='left'>
          <strip size='234'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'><card type='columns' /></strip>
          <strip size='2147483647'><card type='rows' /></strip>
        </edge>
      </cards>
      <simple-id uuid='{{A0000000-0000-4000-8000-00000000000{number}}}' />
    </window>"""


TWO_DATASOURCES_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='26.3' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='26.3' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='26.3'>
      <column caption='Parameter 1' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='1'>
        <calculation class='tableau' formula='1' />
      </column>
    </datasource>
    <datasource caption='Sales' inline='true' name='federated.a' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column datatype='real' name='[Size [cm]]]' role='measure' type='quantitative' />
      <column caption='Cost' datatype='real' name='[Calculation_9]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 2' />
      </column>
      <column caption='Unit Cost' datatype='real' name='[Cost]' role='measure' type='quantitative' />
      <column datatype='real' name='[Ratio: A.B]' role='measure' type='quantitative' />
      <column datatype='date' name='[Due [x]]]' role='dimension' type='ordinal' />
    </datasource>
    <datasource caption='Plan' inline='true' name='federated.b' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Target' datatype='real' name='[Calculation_7]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[Amount] * 3' />
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>{_SHEET_1}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000001}}' />
    </worksheet>
    <worksheet name='Sheet 2'>{_SHEET_2}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000002}}' />
    </worksheet>
    <worksheet name='Blend'>{_BLEND}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000003}}' />
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'>
      <style />
      <size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />
      <zones>
        <zone h='100000' id='1' name='Sheet 1' w='50000' x='0' y='0' />
        <zone h='100000' id='2' name='Sheet 2' w='50000' x='50000' y='0' />
      </zones>
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000004}}' />
    </dashboard>
  </dashboards>
  <windows>{_worksheet_window("Sheet 1", 1)}{_worksheet_window("Sheet 2", 2)}{_worksheet_window("Blend", 3)}
    <window class='dashboard' name='Dash'>
      <viewpoints>
        <viewpoint name='Sheet 1' />
        <viewpoint name='Sheet 2' />
      </viewpoints>
      <active id='-1' />
      <simple-id uuid='{{A0000000-0000-4000-8000-000000000004}}' />
    </window>
  </windows>
</workbook>
"""
