"""Built-in chart engine adapters. Register new engines here."""

from __future__ import annotations

from typing import Any, Dict

from ..paipan import build_paipan


class BuiltinBaziEngine:
    engine_id = "builtin_bazi"
    display_name = "Built-in Bazi Paipan"
    chart_type = "bazi"

    def generate(self, **kwargs: Any) -> Dict[str, Any]:
        return build_paipan(**kwargs)
