"""Cálculo do score de qualidade de um lead e estatísticas agregadas."""

import math

from lume.social import is_social_url

# Pesos por modo de busca. No "sem_site" a ausência de site é o fator principal;
# no "com_site" ela não vale nada e nota/avaliações/telefone dominam
# (oportunidade de vender redesign).
MODES = {
    "sem_site": {"no_site": 40, "rating": 30, "reviews": 30, "phone": 0},
    "todos": {"no_site": 25, "rating": 35, "reviews": 25, "phone": 15},
    "com_site": {"no_site": 0, "rating": 40, "reviews": 40, "phone": 20},
}

DEFAULT_MODE = "sem_site"


def has_real_website(website) -> bool:
    """Tem site próprio — link de rede social (Instagram, WhatsApp etc.) não conta."""
    return bool((website or "").strip()) and not is_social_url(website)


def score_lead(place: dict, mode: str = DEFAULT_MODE) -> dict:
    weights = MODES.get(mode, MODES[DEFAULT_MODE])
    score = 0
    has_site = has_real_website(place.get("website"))
    if not has_site:
        score += weights["no_site"]
    rating = max(0.0, min(place.get("rating") or 0.0, 5.0))
    score += weights["rating"] * rating / 5.0
    reviews = max(0, place.get("reviews") or 0)
    if reviews > 0:
        score += weights["reviews"] * (math.log10(reviews + 1) / math.log10(501))
    if (place.get("phone") or "").strip():
        score += weights["phone"]
    lead = dict(place)
    lead["score"] = round(min(score, 100), 1)
    lead["sem_site"] = not has_site
    return lead


def build_stats(leads: list[dict]) -> dict:
    total = len(leads)
    sem_site = sum(1 for lead in leads if lead.get("sem_site"))
    com_phone = sum(1 for lead in leads if (lead.get("phone") or "").strip())
    avg_rating = (
        round(sum(lead.get("rating") or 0 for lead in leads) / total, 1) if total else 0.0
    )
    return {
        "total": total,
        "sem_site": sem_site,
        "com_phone": com_phone,
        "nota_media": avg_rating,
    }