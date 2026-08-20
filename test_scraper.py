# test_scraper.py
import sys
from urllib.parse import quote_plus
sys.path.insert(0, ".")

from lume.scraper import (
    BlockedError,
    ScraperError,
    build_search_url,
    normalize_card,
    normalize_instagram,
    parse_reviews,
    parse_rating,
)


def test_build_search_url():
    url = build_search_url("pizzarias", "São Paulo")
    assert "google.com/maps/search" in url
    assert "pizzarias" in url
    assert quote_plus("São Paulo") in url
    assert "hl=pt-BR" in url and "gl=br" in url


def test_parse_rating():
    assert parse_rating("Avaliação 4,6 de 5 estrelas") == 4.6
    assert parse_rating("Rated 4.5 out of 5 stars") == 4.5
    assert parse_rating(None) == 0.0
    assert parse_rating("") == 0.0


def test_parse_reviews():
    assert parse_reviews("(123)") == 123
    assert parse_reviews("(1.234)") == 1234
    assert parse_reviews("(12,3 mil)") == 12300
    assert parse_reviews(None) == 0


def test_normalize_card_completo():
    card = {
        "name": "Pizzaria do Zé",
        "rating": "Avaliação 4,8 de 5 estrelas",
        "reviews": "(210)",
        "address": "Av. Paulista, 1000",
        "href": "https://www.google.com/maps/place/Pizzaria",
        "phone": "019988887777",
    }
    out = normalize_card(card)
    assert out["name"] == "Pizzaria do Zé"
    assert out["rating"] == 4.8
    assert out["reviews"] == 210
    assert out["address"] == "Av. Paulista, 1000"
    assert out["maps_url"] == "https://www.google.com/maps/place/Pizzaria"
    assert out["phone"] == "19988887777"


def test_normalize_card_sem_dados():
    out = normalize_card({})
    assert out["name"] == ""
    assert out["rating"] == 0.0
    assert out["reviews"] == 0
    assert out["maps_url"] == ""


def test_excecoes_existem():
    assert issubclass(BlockedError, ScraperError)


def test_normalize_instagram_perfil():
    assert normalize_instagram("https://www.instagram.com/pizzariadoze/") == "https://www.instagram.com/pizzariadoze/"
    assert normalize_instagram("instagram.com/pizzariadoze?igsh=abc123") == "https://www.instagram.com/pizzariadoze/"
    assert normalize_instagram("https://mobile.instagram.com/pizzariadoze") == "https://www.instagram.com/pizzariadoze/"
    assert normalize_instagram("@pizzariadoze") == "https://www.instagram.com/pizzariadoze/"


def test_normalize_instagram_ignora_posts():
    assert normalize_instagram("https://www.instagram.com/p/AbC123/") == ""
    assert normalize_instagram("https://www.instagram.com/reel/AbC123/") == ""


def test_normalize_instagram_vazio():
    assert normalize_instagram("") == ""
    assert normalize_instagram(None) == ""
    assert normalize_instagram("https://facebook.com/pizzariadoze") == ""


def test_normalize_card_inclui_instagram_vazio():
    out = normalize_card({})
    assert out["instagram"] == ""