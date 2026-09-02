"""Fallback: API do Apify (actor s-r/free-google-maps-scraper).

Usado somente quando o scraping local falha/bloqueia E APIFY_TOKEN existe.
"""

import os
import time

import requests

from lume.phones import normalize_phone, whatsapp_from_phone, whatsapp_from_url
from lume.social import is_social_url, normalize_instagram

ACTOR_ID = "s-r~free-google-maps-scraper"
API_BASE = "https://api.apify.com/v2"

FINAL_STATUSES = ("SUCCEEDED", "FAILED", "ABORTED", "TIMED_OUT")


def is_configured() -> bool:
    return bool(os.environ.get("APIFY_TOKEN", "").strip())


def search_maps(query: str, limit: int = 20) -> list[dict]:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Token do Apify não configurado.")

    run = requests.post(
        f"{API_BASE}/acts/{ACTOR_ID}/runs",
        params={"token": token},
        json={
            "queries": [query],
            "max_results_per_query": max(1, min(limit, 400)),
            "hl": "pt-BR",
            "gl": "br",
            "use_cookies": True,
            "use_proxy": False,
        },
        timeout=60,
    )
    run.raise_for_status()
    run_id = run.json().get("data", {}).get("id")
    if not run_id:
        raise RuntimeError("O Apify não retornou um ID de execução.")

    deadline = time.time() + 240
    while time.time() < deadline:
        time.sleep(4)
        status_resp = requests.get(
            f"{API_BASE}/actor-runs/{run_id}",
            params={"token": token},
            timeout=30,
        )
        status_resp.raise_for_status()
        data = status_resp.json().get("data", {})
        status = data.get("status")

        if status == "SUCCEEDED":
            return _fetch_items(token, data.get("defaultDatasetId"))
        if status in ("FAILED", "ABORTED", "TIMED_OUT"):
            raise RuntimeError(f"O actor do Apify falhou (status: {status}).")

    raise RuntimeError("O Apify demorou demais para concluir a busca.")


def _fetch_items(token: str, dataset_id: str | None) -> list[dict]:
    if not dataset_id:
        return []
    items = requests.get(
        f"{API_BASE}/datasets/{dataset_id}/items",
        params={"token": token},
        timeout=60,
    )
    items.raise_for_status()
    return [normalize(row) for row in items.json() if isinstance(row, dict)]


def normalize(row: dict) -> dict:
    place_id = row.get("place_id") or ""
    maps_url = (
        f"https://www.google.com/maps/place/?q=place_id:{place_id}" if place_id else ""
    )
    website = row.get("website") or ""
    phone = normalize_phone(row.get("phone"))
    # Quando o "site" é uma rede social ele não conta como site — mas o
    # Instagram/WhatsApp de lá é contato útil e antes era jogado fora.
    return {
        "name": row.get("name") or "",
        "website": "" if is_social_url(website) else website,
        "phone": phone,
        "whatsapp": whatsapp_from_url(website) or whatsapp_from_phone(phone),
        "instagram": normalize_instagram(website),
        "rating": _to_float(row.get("rating")),
        "reviews": _to_int(row.get("reviews_count")),
        "address": row.get("address") or "",
        "maps_url": maps_url,
    }


def _to_float(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _to_int(value) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0