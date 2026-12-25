"""Public chart-import API with automatic adapter detection.

New paipan software support is added by implementing a ChartImportAdapter and
registering it on `grok_bazi.adapters.REGISTRY`. See README.md.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .adapters import REGISTRY
from .adapters.common import detect_chart_type
from .chart_vocab import MAX_IMPORT_CHARS, PALACE_ORDER, normalize_chart_text

__all__ = [
    "MAX_IMPORT_CHARS",
    "PALACE_ORDER",
    "detect_chart_type",
    "import_chart_text",
    "list_import_adapters",
    "list_chart_engines",
    "normalize_chart_text",
]


def list_import_adapters() -> list:
    return REGISTRY.list_importers()


def list_chart_engines() -> list:
    return REGISTRY.list_engines()


def import_chart_text(
    text: str,
    chart_type: str = "auto",
    adapter: Optional[str] = None,
) -> Dict[str, Any]:
    raw = normalize_chart_text(text)
    if not raw.strip():
        raise ValueError("Imported chart text is empty.")
    resolved = chart_type.strip().lower() if chart_type else "auto"
    if resolved in ("紫微", "紫微斗数", "ziwei_doushu"):
        resolved = "ziwei"
    elif resolved in ("八字",):
        resolved = "bazi"
    elif resolved not in ("auto", "bazi", "ziwei"):
        raise ValueError("chart_type must be 'auto', 'bazi', or 'ziwei'.")

    chosen = REGISTRY.detect_importer(raw, chart_type=resolved, adapter_id=adapter)
    payload = chosen.parse(raw, chart_type=resolved)
    payload["adapter_id"] = chosen.adapter_id
    payload["adapter_name"] = chosen.display_name
    if resolved in ("bazi", "ziwei") and payload.get("chart_type") != resolved:
        # Honor explicit chart_type by re-parsing with a matching generic adapter.
        fallback_id = "generic_ziwei" if resolved == "ziwei" else "generic_bazi"
        if chosen.adapter_id != fallback_id:
            payload = REGISTRY.get_importer(fallback_id).parse(raw, chart_type=resolved)
            payload["adapter_id"] = fallback_id
    return payload
