"""Tests for the input models and placement of the dashboard add tools."""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardContainerInput,
    AddDashboardFilterInput,
    AddDashboardObjectInput,
)


@pytest.mark.parametrize(
    ("model", "fields"),
    [
        (
            AddDashboardObjectInput,
            {"filepath": "a.twb", "dashboard_name": "D", "object_type": "blank"},
        ),
        (
            AddDashboardFilterInput,
            {
                "filepath": "a.twb",
                "dashboard_name": "D",
                "worksheet_name": "S",
                "field_name": "Region",
            },
        ),
        (
            AddDashboardContainerInput,
            {"filepath": "a.twb", "dashboard_name": "D", "container_type": "vertical"},
        ),
    ],
)
def test_add_models_reject_unknown_keys(
    model: type[BaseModel], fields: dict[str, Any]
) -> None:
    """A mistyped key fails validation instead of being ignored."""
    model.model_validate(fields)
    with pytest.raises(ValidationError, match="unknown_key"):
        model.model_validate({**fields, "unknown_key": 1})
