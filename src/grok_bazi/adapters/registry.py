"""Pluggable registry for chart import adapters and built-in engines."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .base import ChartEngineAdapter, ChartImportAdapter


class AdapterRegistry:
    def __init__(self) -> None:
        self._importers: Dict[str, ChartImportAdapter] = {}
        self._engines: Dict[str, ChartEngineAdapter] = {}

    def register_importer(self, adapter: ChartImportAdapter) -> ChartImportAdapter:
        self._importers[adapter.adapter_id] = adapter
        return adapter

    def register_engine(self, adapter: ChartEngineAdapter) -> ChartEngineAdapter:
        self._engines[adapter.engine_id] = adapter
        return adapter

    def get_importer(self, adapter_id: str) -> ChartImportAdapter:
        if adapter_id not in self._importers:
            known = ", ".join(self._importers) or "(none)"
            raise ValueError(f"Unknown chart import adapter '{adapter_id}'. Known: {known}")
        return self._importers[adapter_id]

    def get_engine(self, engine_id: str) -> ChartEngineAdapter:
        if engine_id not in self._engines:
            known = ", ".join(self._engines) or "(none)"
            raise ValueError(f"Unknown chart engine '{engine_id}'. Known: {known}")
        return self._engines[engine_id]

    def list_importers(self) -> List[Dict[str, Any]]:
        return [
            {
                "adapter_id": adapter.adapter_id,
                "display_name": adapter.display_name,
                "chart_types": list(adapter.chart_types),
            }
            for adapter in self._importers.values()
        ]

    def list_engines(self) -> List[Dict[str, Any]]:
        return [
            {
                "engine_id": engine.engine_id,
                "display_name": engine.display_name,
                "chart_type": engine.chart_type,
            }
            for engine in self._engines.values()
        ]

    def detect_importer(
        self,
        text: str,
        chart_type: str = "auto",
        adapter_id: Optional[str] = None,
    ) -> ChartImportAdapter:
        if adapter_id and adapter_id not in ("auto", ""):
            adapter = self.get_importer(adapter_id)
            if chart_type not in ("auto", "", None) and chart_type not in adapter.chart_types and "both" not in adapter.chart_types:
                raise ValueError(
                    f"Adapter '{adapter_id}' does not support chart_type '{chart_type}'."
                )
            return adapter

        ranked = []
        for adapter in self._importers.values():
            if chart_type not in ("auto", "", None) and chart_type not in adapter.chart_types and "both" not in adapter.chart_types:
                continue
            score = adapter.detect_score(text)
            if score > 0:
                ranked.append((score, adapter.adapter_id, adapter))
        if not ranked:
            raise ValueError("No chart import adapter could recognize this text.")
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return ranked[0][2]


REGISTRY = AdapterRegistry()
