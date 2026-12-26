"""Pydantic input models and path types shared by several tools."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

WorkbookPath = Annotated[
    str,
    Field(description="Workbook path, relative to the project folder", min_length=1),
]


class ReadWorkbookInput(BaseModel):
    """Input for reading workbook structure."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a workbook file.

        Returns:
            The path, unchanged.

        Raises:
            ValueError: If the path does not end in .twb or .twbx.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


class DatasourceSelector(BaseModel):
    """Input that requires selecting a datasource within a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(
        default=None,
        description="Name of the datasource to target. If omitted and there is only one datasource, it will be used automatically. Otherwise lists available datasources.",
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a workbook file.

        Returns:
            The path, unchanged.

        Raises:
            ValueError: If the path does not end in .twb or .twbx.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v
