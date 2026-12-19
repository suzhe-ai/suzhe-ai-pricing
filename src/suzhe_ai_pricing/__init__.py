"""Zero-dependency CLI & SDK for SuZhe AI pricing benchmarks and live JSON APIs."""

from __future__ import annotations

from .calculator import (
    CURRENCY_RATES,
    MODELS,
    ModelRate,
    compare_models,
    estimate_tokens,
    recommend_plan,
)
from .client import (
    CATALOG_URL,
    QA_URL,
    STATUS_URL,
    SuZheApiError,
    fetch_catalog,
    fetch_json,
    fetch_qa,
    fetch_status,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "CATALOG_URL",
    "CURRENCY_RATES",
    "MODELS",
    "ModelRate",
    "QA_URL",
    "STATUS_URL",
    "SuZheApiError",
    "compare_models",
    "estimate_tokens",
    "fetch_catalog",
    "fetch_json",
    "fetch_qa",
    "fetch_status",
    "recommend_plan",
]
