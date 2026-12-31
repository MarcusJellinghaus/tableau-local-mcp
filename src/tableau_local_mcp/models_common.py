"""Pydantic input models and path types shared by several tools."""

from typing import Annotated

from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Stripped here, not by the model: some models keep their other strings as given.
WorkbookPath = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    Field(description="Workbook path, relative to the project folder", min_length=1),
]


RemoveAll = Annotated[
    bool, Field(description="True removes all; give no name then", default=False)
]


def _removal_target(
    name: str | None,
    remove_all: bool,
    existing: list[str],
    what: str,
    name_input: str,
    *,
    nothing: str,
) -> str | None:
    """Apply the rule of the remove tools: remove the one named, or all on request.

    A name of only spaces counts as left out, so no empty input removes everything.

    Args:
        name: The name input as given.
        remove_all: Whether the call asks to remove all.
        existing: What there is to remove, as the refusal lists it.
        what: What and where, e.g. "filters on 'Sheet 1'".
        name_input: The input that names one.
        nothing: The message when there is nothing to remove.

    Returns:
        The name to remove, or None for all.

    Raises:
        ToolFailure: If a name comes with remove_all, there is nothing to remove, or
            neither is given; the last message lists ``existing``.
    """
    name = name.strip() if name else None
    if name and remove_all:
        raise ToolFailure(f"Give either {name_input} or remove_all=true, not both.")
    if not existing:
        raise ToolFailure(nothing)
    if not name and not remove_all:
        raise ToolFailure(
            f"Give {name_input} or remove_all=true. "
            f"{what[0].upper()}{what[1:]}: {', '.join(existing)}."
        )
    return name or None


class ToolInput(BaseModel):
    """Base of every tool input: an input the model doesn't know is refused."""

    model_config = ConfigDict(extra="forbid")


class ReadWorkbookInput(ToolInput):
    """Input for reading workbook structure."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath


class DatasourceInput(ToolInput):
    """Input that requires selecting a datasource within a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )


class DatasourceSelector(DatasourceInput):
    """Input of the list tools that show the details of the items named."""

    name: str | None = Field(
        default=None,
        description="Show details of the items whose caption or internal name contains this text",
    )
