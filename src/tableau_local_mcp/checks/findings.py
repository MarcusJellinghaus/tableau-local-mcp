"""What a check finds: one problem or warning, with its kind and its owner."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

Severity = Literal["problem", "warning"]


@dataclass(frozen=True)
class Finding:
    """One thing a check found in a workbook.

    Attributes:
        severity: "problem" (Tableau may refuse the file) or "warning".
        kind: What was checked, e.g. "schema", "shelf" or "package"; selects the repair hint.
        owner: Where it was found, e.g. "worksheet 'Sheet 1'", "workbook" or "package".
        message: What was found, without the owner.
    """

    severity: Severity
    kind: str
    owner: str
    message: str

    @property
    def key(self) -> tuple[str, str, str]:
        """(kind, owner, message): holds no position, so a file and its tree compare equal."""
        return (self.kind, self.owner, self.message)

    @property
    def text(self) -> str:
        """The owner and the message in one line."""
        return f"{self.owner}: {self.message}"


def problems(findings: Iterable[Finding]) -> list[Finding]:
    """Return the findings that are problems, in order."""
    return [finding for finding in findings if finding.severity == "problem"]
