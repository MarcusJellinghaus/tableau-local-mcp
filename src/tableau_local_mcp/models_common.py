"""Pydantic input models shared by several tools."""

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
    filepath: str = Field(
        ...,
        description="Absolute path to a .twb or .twbx file",
        min_length=1,
    )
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
