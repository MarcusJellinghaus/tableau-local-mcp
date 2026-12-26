"""The base workbook and the case type of the schema check of every modifying tool."""

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

Tool = Callable[[Any], Coroutine[Any, Any, str]]
Call = tuple[Tool, type[BaseModel], dict[str, Any]]

# A static 26.3 workbook the schema accepts. The worksheets, the dashboard and the windows
# were written by tableau_create_worksheet and tableau_create_dashboard, so a case starts
# from what the tools produce; kept static so that a tool change can't change the base.
BASE_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='26.3' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='26.3' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='26.3'>
      <aliases enabled='yes' />
      <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
        <range granularity='1' max='100' min='0' />
      </column>
    </datasource>
    <datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Amount])' />
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Sales' name='federated.sales' />
          </datasources>
          <datasource-dependencies datasource='federated.sales'>
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
          </datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
            <encodings>
              <color column='[federated.sales].[none:Region:nk]' />
            </encodings>
          </pane>
        </panes>
        <rows>[federated.sales].[none:Region:nk]</rows>
        <cols>[federated.sales].[sum:Amount:qk]</cols>
      </table>
      <simple-id uuid='{DD38AC73-3892-4B5F-8546-8B7F52DBA722}' />
    </worksheet>
    <worksheet name='Sheet 2'>
      <table>
        <view>
          <datasources>
            <datasource caption='Sales' name='federated.sales' />
          </datasources>
          <datasource-dependencies datasource='federated.sales'>
            <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
            <column-instance column='[Order Date]' derivation='None' name='[none:Order Date:ok]' pivot='key' type='ordinal' />
            <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
            <column-instance column='[Amount]' derivation='Sum' name='[sum:Amount:qk]' pivot='key' type='quantitative' />
          </datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Automatic' />
            <encodings />
          </pane>
        </panes>
        <rows>[federated.sales].[none:Order Date:ok]</rows>
        <cols>[federated.sales].[sum:Amount:qk]</cols>
      </table>
      <simple-id uuid='{F4B9534B-5B29-4D7B-A033-0D395938730D}' />
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'>
      <style />
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' sizing-mode='fixed' />
      <datasources />
      <zones>
        <zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='100000' id='3' param='vert' type-v2='layout-flow' w='100000' x='0' y='0'>
            <zone h='6000' id='4' type-v2='title' w='100000' x='0' y='0' />
            <zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />
          </zone>
        </zone>
      </zones>
      <devicelayouts>
        <devicelayout name='Phone'>
          <size sizing-mode='vscroll' />
        </devicelayout>
      </devicelayouts>
      <simple-id uuid='{C843F1C6-2BEF-4F76-A998-BC982F7B666F}' />
    </dashboard>
  </dashboards>
  <windows>
    <window class='worksheet' hidden='true' name='Sheet 1'>
      <cards>
        <edge name='left'>
          <strip size='234'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='0'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <simple-id uuid='{8CE90A70-9CAB-44A5-BB0C-41CD427BD326}' />
    </window>
    <window class='worksheet' hidden='true' name='Sheet 2'>
      <cards>
        <edge name='left'>
          <strip size='234'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='0'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <simple-id uuid='{100BA534-B2CB-464D-B8EA-AB6C8A095C23}' />
    </window>
    <window class='dashboard' name='Dash'>
      <viewpoints>
        <viewpoint name='Sheet 1' />
      </viewpoints>
      <active id='-1' />
      <device-preview />
      <simple-id uuid='{462EC1CE-8024-4A43-8AC9-6A71FF558FFC}' />
    </window>
  </windows>
</workbook>
"""


def _replace_once(text: str, old: str, new: str) -> str:
    """Replace old by new; raise if old does not occur exactly once.

    So a change to BASE_TWB can't leave an edit silently unapplied.
    """
    count = text.count(old)
    if count != 1:
        raise ValueError(f"expected one occurrence, found {count}: {old!r}")
    return text.replace(old, new)


_SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
)

_SALES_CONNECTION = """
      <connection class='textscan' directory='.' filename='a.csv'>
        <relation name='a.csv' table='[a#csv]' type='table'>
          <columns>
            <column datatype='real' name='Profit Ratio' ordinal='0' />
            <column datatype='real' name='Units' ordinal='1' />
            <column datatype='string' name='Segment' ordinal='2' />
          </columns>
        </relation>
      </connection>"""

_SALES_END = "    </datasource>\n  </datasources>"

_SALES_TAIL_AND_TARGETS = """      <column datatype='real' name='[Units]' role='measure' type='quantitative' />
      <column datatype='integer' name='[Quantity]' role='measure' type='quantitative' />
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <datasource-dependencies datasource='Parameters'>
        <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
          <calculation class='tableau' formula='10' />
          <range granularity='1' max='100' min='0' />
        </column>
      </datasource-dependencies>
      <datasource-dependencies datasource='federated.targets'>
        <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
          <calculation class='tableau' formula='SUM([Target])' />
        </column>
      </datasource-dependencies>
    </datasource>
    <datasource caption='Targets' inline='true' name='federated.targets' version='26.3'>
      <column caption='Target' datatype='real' name='[Target]' role='measure' type='quantitative' />
      <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Target])' />
      </column>
    </datasource>
  </datasources>"""

# BASE_TWB plus copies of another datasource's fields in Sales: <datasource-dependencies>
# holding the parameter Threshold and Goal, a calculated field of Targets. Sales also gets
# a connection with raw columns and two own measures without caption, Units and Quantity.
COPIES_TWB = _replace_once(
    _replace_once(BASE_TWB, _SALES_OPEN, _SALES_OPEN + _SALES_CONNECTION),
    _SALES_END,
    _SALES_TAIL_AND_TARGETS,
)


_REGION_INSTANCE = (
    "<column-instance column='[Region]' derivation='None' name='[none:Region:nk]'"
    " pivot='key' type='nominal' />"
)

# A field of Sales that happens to share the parameter's internal name
_DECOY = """
            <column caption='Decoy' datatype='integer' name='[Parameter 1]' role='measure' type='quantitative' value='10'>
              <calculation class='tableau' formula='10' />
            </column>"""

_VIEW_DEPS_END = (
    "          </datasource-dependencies>\n          <aggregation value='true' />"
)

_SHEET_1_COPY = """          </datasource-dependencies>
          <datasource-dependencies datasource='Parameters'>
            <column caption='Threshold' datatype='integer' default-format='n#,##0' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
              <calculation class='tableau' formula='10' />
              <range granularity='1' max='100' min='0' />
            </column>
            <column-instance column='[Parameter 1]' derivation='None' name='[none:Parameter 1:qk]' pivot='key' type='quantitative' />
          </datasource-dependencies>
          <aggregation value='true' />"""

_SHEET_2_COPY = """          </datasource-dependencies>
          <datasource-dependencies datasource='Parameters'>
            <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative'>
              <range granularity='1' max='100' min='0' />
            </column>
          </datasource-dependencies>
          <aggregation value='true' />"""

_DASH_COPY = """<datasources />
      <datasource-dependencies datasource='Parameters'>
        <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='7'>
          <calculation class='tableau' formula='7' />
          <range granularity='1' max='50' min='0' />
        </column>
      </datasource-dependencies>"""

_SALES_COPY = """      <datasource-dependencies datasource='Parameters'>
        <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
          <calculation class='tableau' formula='10' />
          <range granularity='1' max='100' min='0' />
        </column>
      </datasource-dependencies>
"""


def parameter_copies(twb: str) -> str:
    """Add copies of the parameter Threshold ([Parameter 1]) to a workbook text.

    Sheet 1 gets a full copy with a format and a column-instance, plus a decoy of the same
    name in its Sales dependencies; Sheet 2 a copy without value and calculation; the
    dashboard Dash an outdated copy (value 7, max 50); Sales a full copy.

    Returns:
        The workbook text with the copies.
    """
    sheet_1, sep, rest = twb.partition("<worksheet name='Sheet 2'>")
    sheet_1 = _replace_once(sheet_1, _REGION_INSTANCE, _REGION_INSTANCE + _DECOY)
    sheet_1 = _replace_once(sheet_1, _VIEW_DEPS_END, _SHEET_1_COPY)
    sheet_1 = _replace_once(sheet_1, _SALES_END, _SALES_COPY + _SALES_END)
    rest = _replace_once(rest, _VIEW_DEPS_END, _SHEET_2_COPY)
    rest = _replace_once(rest, "<datasources />", _DASH_COPY)
    return sheet_1 + sep + rest


@dataclass(frozen=True)
class Case:
    """One call of a modifying tool on BASE_TWB, whose result the schema must accept."""

    id: str  # pytest id, "<tool>-<option>"
    tool: Tool
    model: type[BaseModel]
    args: dict[str, Any]  # without filepath
    xpath: str | None = None  # must match after the call: the value check
    setup: tuple[Call, ...] = ()  # (tool, model, args) run first, must not fail
    prepare: Callable[[str], str] | None = None  # edits BASE_TWB text for a variant


@dataclass(frozen=True)
class ReplyCase(Case):
    """A call whose reply is checked: notes that must stay, and identifiers that must work."""

    expect: tuple[str, ...] = ()  # texts the reply must contain
    absent: tuple[str, ...] = ()  # texts the reply must not contain
    then: Callable[[str], Call] | None = (
        None  # a call built from the reply; must succeed
    )


def run_call(tool: Tool, model: type[BaseModel], args: dict[str, Any]) -> str:
    """Validate args with model and run the tool.

    Returns:
        The tool's reply.
    """
    return asyncio.run(tool(model.model_validate(args)))


def start_case(case: Case, path: Path) -> dict[str, str]:
    """Write BASE_TWB (through case.prepare) to path and run case.setup on it.

    Returns:
        {"filepath": path}, the argument every call of the case needs.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        case.prepare(BASE_TWB) if case.prepare else BASE_TWB, encoding="utf-8"
    )
    filepath = {"filepath": str(path)}
    for tool, model, args in case.setup:
        run_call(tool, model, {**filepath, **args})
    return filepath
