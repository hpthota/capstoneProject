"""Chroma product telemetry no-op: avoids PostHog capture API mismatch (posthog>=6 vs chromadb). See ``README.md`` in this package."""

from __future__ import annotations

from overrides import override

from chromadb.config import System
from chromadb.telemetry.product import ProductTelemetryClient, ProductTelemetryEvent


class NoOpProductTelemetry(ProductTelemetryClient):
    def __init__(self, system: System) -> None:
        super().__init__(system)

    @override
    def capture(self, event: ProductTelemetryEvent) -> None:
        return None
