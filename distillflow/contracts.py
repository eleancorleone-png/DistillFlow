"""D2 v1 preliminary envelopes; shape only, never authorization."""
from dataclasses import dataclass
from typing import Mapping, Any, Protocol

@dataclass(frozen=True)
class Command:
    schema_version: str
    command_id: str
    principal_id: str
    project_id: str
    expected_revision: str
    kind: str
    payload: Mapping[str, Any]

@dataclass(frozen=True)
class ErrorEnvelope:
    code: str
    retry_class: str
    certainty: str
    next_action: str
    evidence_ref: str | None

@dataclass(frozen=True)
class SyntheticRequest:
    schema_version: str
    fixture_id: str
    text: str

@dataclass(frozen=True)
class SyntheticResult:
    fixture_id: str
    text: str
    evidence_kind: str = "synthetic_only"

class SyntheticAdapter(Protocol):
    def echo(self, request: SyntheticRequest) -> SyntheticResult: ...
