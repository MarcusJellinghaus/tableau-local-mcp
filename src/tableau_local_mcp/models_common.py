"""Pydantic input models and path types shared by several tools."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Stripped here, not by the model: some models keep their other strings as given.
WorkbookPath = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    Field(description="Workbook path, relative to the project folder", min_length=1),
]


class ReadWorkbookInput(BaseModel):
    """Input for reading workbook structure."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath


class DatasourceSelector(BaseModel):
    """Input that requires selecting a datasource within a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None,
        description="Name of the datasource to target. If omitted and there is only one datasource, it will be used automatically. Otherwise lists available datasources.",
    )
