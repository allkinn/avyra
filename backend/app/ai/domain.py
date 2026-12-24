from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True)
class AIMessage:
    role: str
    content: str

@dataclass(frozen=True)
class GenerationRequest:
    model_id: str
    messages: list[AIMessage]
    system_instruction: str | None = None
    max_output_tokens: int = 2048
    temperature: float | None = None

@dataclass(frozen=True)
class ModelInfo:
    model_id: str
    display_name: str
    capabilities: dict[str, Any] = field(default_factory=dict)
    context_window: int | None = None
    max_output_tokens: int | None = None

@dataclass(frozen=True)
class GenerationResult:
    content: str
    provider: str
    model_id: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    finish_reason: str | None = None
    latency_ms: int = 0
    request_id: str | None = None

class ProviderError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable
