from dataclasses import dataclass
from typing import Any, Literal


@dataclass
class ModelRecord:
    model_id: str
    provider: str
    name: str
    source_url: str
    status: str = "active"
    context_length: int | None = None
    input_price_per_million: float | None = None
    output_price_per_million: float | None = None


EventType = Literal["removed", "deprecated", "added", "price_changed", "context_changed"]


@dataclass
class DigestEvent:
    event_type: EventType
    severity: Literal["breaking", "info"]
    source_id: str
    provider: str
    model_id: str
    title: str
    summary: str
    details: dict[str, Any]
    source_url: str
    detected_at: str
    verified: bool


@dataclass
class SourceError:
    source_id: str
    source_name: str
    stage: Literal["fetch", "parse", "llm_clean"]
    message: str


@dataclass
class DigestReport:
    generated_at: str
    events: list[DigestEvent]
    errors: list[SourceError]
    baselines: dict[str, int]
    mode: str = "daily"
