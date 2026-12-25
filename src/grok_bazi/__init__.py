"""grok-bazi-match: Zodiac & Bazi Compatibility Matching + Paipan Engine."""

__version__ = "0.2.0"

from .chart_import import detect_chart_type, import_chart_text, list_chart_engines, list_import_adapters
from .chart_struct import structure_chart, structure_from_import, structure_from_paipan
from .engine import PersonInput, evaluate_match, format_markdown_report
from .paipan import CITY_LONGITUDES, build_paipan, format_paipan_markdown
from .providers import (
    SUPPORTED_PROVIDERS,
    generate_chart_narrative,
    generate_narrative,
    generate_paipan_narrative,
)

__all__ = [
    "__version__",
    "PersonInput",
    "evaluate_match",
    "format_markdown_report",
    "CITY_LONGITUDES",
    "build_paipan",
    "format_paipan_markdown",
    "SUPPORTED_PROVIDERS",
    "generate_narrative",
    "generate_paipan_narrative",
    "generate_chart_narrative",
    "detect_chart_type",
    "import_chart_text",
    "list_import_adapters",
    "list_chart_engines",
    "structure_chart",
    "structure_from_import",
    "structure_from_paipan",
]
