# ruff: noqa: D102, UP045
"""Pydantic input models shared by several tools."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ReadWorkbookInput(BaseModel):
    """Input for reading workbook structure."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ...,
        description="Absolute path to a .twb or .twbx file (e.g., '/Users/you/Documents/My Tableau Repository/Workbooks/Superstore.twb')",
        min_length=1,
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


class DatasourceSelector(BaseModel):
    """Input that requires selecting a datasource within a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ...,
        description="Absolute path to a .twb or .twbx file",
        min_length=1,
    )
    datasource_name: Optional[str] = Field(
        default=None,
        description="Name of the datasource to target. If omitted and there is only one datasource, it will be used automatically. Otherwise lists available datasources.",
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v
