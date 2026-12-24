"""grok-bazi-match: Zodiac & Bazi Compatibility Matching + Paipan Engine."""

__version__ = "0.1.0"

from .engine import PersonInput, evaluate_match, format_markdown_report
from .paipan import CITY_LONGITUDES, build_paipan, format_paipan_markdown
from .providers import SUPPORTED_PROVIDERS, generate_narrative, generate_paipan_narrative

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
]
