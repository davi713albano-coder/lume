"""Lume — motor de prospecção de leads no Google Maps.

Os submódulos são carregados sob demanda: importar `lume.phones` não deve
arrastar Playwright, `requests` e openpyxl junto.
"""

import importlib

__all__ = [
    "apify_client",
    "db",
    "export",
    "phones",
    "scoring",
    "scraper",
    "social",
    "stealth",
]


def __getattr__(name: str):
    if name in __all__:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
