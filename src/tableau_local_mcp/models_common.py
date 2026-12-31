"""Pydantic input models and path types shared by several tools."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Stripped here, not by the model: some models keep their other strings as given.
WorkbookPath = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    Field(description="Workbook path, relative to the project folder", min_length=1),
]


class ToolInput(BaseModel):
    """Base of every tool input: an input the model doesn't know is refused."""

    model_config = ConfigDict(extra="forbid")


class ReadWorkbookInput(ToolInput):
    """Input for reading workbook structure."""

    model_config = ConfigDict(str_strip_whitespace=True)
    filepath: WorkbookPath


class DatasourceInput(ToolInput):
    """Input that requires selecting a datasource within a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )


class DatasourceSelector(DatasourceInput):
    """Input of the list tools that show the details of the items named."""

    name: str | None = Field(
        default=None,
        description="Show details of the items whose caption or internal name contains this text",
    )
