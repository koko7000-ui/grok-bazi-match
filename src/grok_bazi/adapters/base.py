"""Adapter protocols for chart import and built-in paipan engines."""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, Tuple


class ChartImportAdapter(Protocol):
    """Parse one family of external chart exports into a canonical dict."""

    adapter_id: str
    display_name: str
    chart_types: Tuple[str, ...]

    def detect_score(self, text: str) -> int:
        """Return 0 if this adapter should not handle the text; higher is better."""

    def parse(self, text: str, chart_type: str = "auto") -> Dict[str, Any]:
        """Parse normalized or raw chart text into the canonical import payload."""


class ChartEngineAdapter(Protocol):
    """Built-in deterministic chart generator (Bazi today; Zi Wei later)."""

    engine_id: str
    display_name: str
    chart_type: str

    def generate(self, **kwargs: Any) -> Dict[str, Any]:
        """Return a native engine payload (e.g. build_paipan result)."""
