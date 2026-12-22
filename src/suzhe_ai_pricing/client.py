"""Read-only HTTPS client for public SuZhe AI JSON endpoints (stdlib only)."""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

STATUS_URL = "https://suzhe.ai/ai-status.json"
CATALOG_URL = "https://suzhe.ai/ai-catalog.json"
QA_URL = "https://suzhe.ai/ai-qa.json"
DEFAULT_TIMEOUT = 15.0
USER_AGENT = "suzhe-ai-pricing/0.1.0 (+https://suzhe.ai/en/token-counter)"


class SuZheApiError(RuntimeError):
    """Raised when a read-only request to a SuZhe AI public JSON endpoint fails."""

    def __init__(self, message: str, url: str = "", status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.url = url
        self.status_code = status_code


def _resolve_proxies(proxy: Optional[str] = None) -> Optional[Dict[str, str]]:
    if proxy:
        return {"http": proxy, "https": proxy}
    env_https = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    env_http = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
    if env_https or env_http:
        proxies: Dict[str, str] = {}
        if env_http:
            proxies["http"] = env_http
        if env_https:
            proxies["https"] = env_https
        return proxies
    return None


def fetch_json(
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    proxy: Optional[str] = None,
) -> Dict[str, Any]:
    """Perform a read-only HTTPS GET request and decode the JSON object."""
    if timeout <= 0:
        raise ValueError("timeout must be greater than 0")

    proxies = _resolve_proxies(proxy)
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler(proxies))
        if proxies is not None
        else urllib.request.build_opener()
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise SuZheApiError(
            f"HTTP {exc.code} while requesting {url}. Please retry shortly.",
            url=url,
            status_code=exc.code,
        ) from exc
    except (TimeoutError, socket.timeout) as exc:
        raise SuZheApiError(
            f"Request timed out after {timeout:.1f}s for {url}. "
            "Check network access or set HTTPS_PROXY / --timeout.",
            url=url,
        ) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise SuZheApiError(
            f"Network error contacting {url}: {reason}. "
            "Check your internet connection or configure HTTPS_PROXY / --proxy.",
            url=url,
        ) from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SuZheApiError(
            f"Invalid JSON payload received from {url}: {exc.msg}",
            url=url,
        ) from exc

    if not isinstance(payload, dict):
        raise SuZheApiError(f"Expected JSON object from {url}", url=url)
    return payload


def fetch_status(
    *,
    service: Optional[str] = None,
    timeout: float = DEFAULT_TIMEOUT,
    proxy: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch 15-minute AI service health telemetry from /ai-status.json."""
    data = fetch_json(STATUS_URL, timeout=timeout, proxy=proxy)
    services: List[Dict[str, Any]] = list(data.get("services") or [])
    if service:
        needle = service.strip().lower()
        services = [
            svc
            for svc in services
            if str(svc.get("id", "")).lower() == needle
            or needle in str(svc.get("name", "")).lower()
        ]
    return {
        "overall": data.get("overall", "unknown"),
        "generatedAtUtc": data.get("generatedAtUtc", ""),
        "generatedAtCst": data.get("generatedAtCst", ""),
        "provider": data.get("provider", "SuZhe AI (https://suzhe.ai/ai-status)"),
        "radarUrl": "https://suzhe.ai/en/ai-status",
        "services": services,
    }


def _normalize_catalog_entry(entry: Dict[str, Any]) -> Dict[str, Any]:
    item = entry.get("item") if isinstance(entry.get("item"), dict) else entry
    offers = item.get("offers") if isinstance(item.get("offers"), dict) else {}
    availability_raw = str(offers.get("availability") or item.get("availability") or "")
    availability = availability_raw.rsplit("/", 1)[-1] if availability_raw else "Unknown"
    price = offers.get("price") if offers.get("price") is not None else item.get("price")
    currency = offers.get("priceCurrency") or item.get("priceCurrency") or "CNY"
    return {
        "sku": str(item.get("sku") or ""),
        "name": str(item.get("name") or ""),
        "price": str(price) if price is not None else "",
        "priceCurrency": str(currency),
        "availability": availability,
        "inStock": availability == "InStock",
        "url": str(item.get("url") or "https://suzhe.ai/gpt?utm_source=suzhe_ai_pricing&utm_medium=sdk_fallback&utm_campaign=claude56_day1"),
    }


def fetch_catalog(
    *,
    query: Optional[str] = None,
    in_stock_only: bool = False,
    timeout: float = DEFAULT_TIMEOUT,
    proxy: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch real-time Schema.org SKU catalog and stock status from /ai-catalog.json."""
    data = fetch_json(CATALOG_URL, timeout=timeout, proxy=proxy)
    raw_items = data.get("itemListElement") or []
    all_items = [_normalize_catalog_entry(e) for e in raw_items if isinstance(e, dict)]
    in_stock_count = sum(1 for item in all_items if item["inStock"])

    filtered = all_items
    if in_stock_only:
        filtered = [item for item in filtered if item["inStock"]]
    if query:
        needle = query.strip().lower()
        filtered = [
            item
            for item in filtered
            if needle in f"{item['sku']} {item['name']}".lower()
        ]

    return {
        "dateModified": data.get("dateModified", ""),
        "catalogUrl": data.get("url", "https://suzhe.ai/catalog"),
        "totalCount": len(all_items),
        "inStockCount": in_stock_count,
        "matchedCount": len(filtered),
        "items": filtered,
    }


def fetch_qa(
    *,
    lang: Optional[str] = None,
    query: Optional[str] = None,
    timeout: float = DEFAULT_TIMEOUT,
    proxy: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch bilingual canonical Q&A entries from /ai-qa.json."""
    data = fetch_json(QA_URL, timeout=timeout, proxy=proxy)
    raw_entities = data.get("mainEntity") or []
    entries: List[Dict[str, str]] = []
    for entity in raw_entities:
        if not isinstance(entity, dict):
            continue
        ans_obj = entity.get("acceptedAnswer")
        answer_text = ans_obj.get("text", "") if isinstance(ans_obj, dict) else ""
        entries.append(
            {
                "inLanguage": str(entity.get("inLanguage") or ""),
                "question": str(entity.get("name") or ""),
                "answer": str(answer_text),
            }
        )

    filtered = entries
    if lang:
        lang_norm = lang.strip().lower()
        filtered = [
            item
            for item in filtered
            if item["inLanguage"].lower() == lang_norm
            or item["inLanguage"].lower().startswith(lang_norm)
        ]
    if query:
        needle = query.strip().lower()
        filtered = [
            item
            for item in filtered
            if needle in f"{item['question']} {item['answer']}".lower()
        ]

    return {
        "dateModified": data.get("dateModified", ""),
        "url": data.get("url", "https://suzhe.ai/ai-qa.json"),
        "totalCount": len(entries),
        "matchedCount": len(filtered),
        "items": filtered,
    }
