"""Stable records for the local review report."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any

@dataclass(frozen=True)
class AddedLine:
    path: str
    number: int
    text: str

@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    summary: str
    path: str | None
    line: int | None
    evidence: str
    verification_status: str = "static_evidence"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
