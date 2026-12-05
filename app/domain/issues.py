from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Issue:
    """One data-quality problem. Machine-readable code + human message."""

    field: str
    code: str
    message: str
