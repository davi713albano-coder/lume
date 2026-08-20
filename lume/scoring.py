"""Cálculo do score de qualidade de um lead e estatísticas agregadas."""

import math

from lume.social import is_social_url

WEIGHT_NO_SITE = 40
WEIGHT_RATING = 30
WEIGHT_REVIEWS = 30


def has_real_website(website) -> bool:
    """Tem site próprio — link de rede social (Instagram, WhatsApp etc.) não conta."""
    return bool((website or "").strip()) and not is_social_url(website)


def score_lead(place: dict) -> dict:
    score = 0
    has_site = has_real_website(place.get("website"))
    if not has_site:
        score += WEIGHT_NO_SITE
    rating = max(0.0, min(place.get("rating") or 0.0, 5.0))
    score += WEIGHT_RATING * rating / 5.0
    reviews = max(0, place.get("reviews") or 0)
    if reviews > 0:
        score += WEIGHT_REVIEWS * (math.log10(reviews + 1) / math.log10(501))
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