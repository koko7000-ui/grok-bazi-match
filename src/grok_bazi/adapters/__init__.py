"""Chart import adapters and built-in engine registry."""

from .engines import BuiltinBaziEngine
from .horosa import HorosaAdapter
from .importers import (
    GenericBaziAdapter,
    GenericZiweiAdapter,
    JsonChartAdapter,
    MarkdownTableAdapter,
    WenmoTianjiAdapter,
    WenzhenBaziAdapter,
    XingqueAdapter,
)
from .registry import REGISTRY, AdapterRegistry

# Built-in registrations. Additional adapters can call REGISTRY.register_* at import time.
REGISTRY.register_engine(BuiltinBaziEngine())
for _adapter in (
    JsonChartAdapter(),
    HorosaAdapter(),
    WenmoTianjiAdapter(),
    WenzhenBaziAdapter(),
    XingqueAdapter(),
    MarkdownTableAdapter(),
    GenericZiweiAdapter(),
    GenericBaziAdapter(),
):
    REGISTRY.register_importer(_adapter)

__all__ = [
    "AdapterRegistry",
    "REGISTRY",
    "BuiltinBaziEngine",
    "HorosaAdapter",
    "JsonChartAdapter",
    "MarkdownTableAdapter",
    "WenmoTianjiAdapter",
    "WenzhenBaziAdapter",
    "XingqueAdapter",
    "GenericZiweiAdapter",
    "GenericBaziAdapter",
]
