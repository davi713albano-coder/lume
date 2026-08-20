# test_apify_client.py
import sys
sys.path.insert(0, ".")

from lume.apify_client import normalize


def test_normalize_formato_apify():
    row = {
        "name": "Pizzaria do Zé",
        "phone": "+55 11 98888-7777",
        "website": "http://pizzaria.com.br",
        "rating": 4.5,
        "reviews_count": 30,
        "address": "Av. Paulista, 1000",
        "place_id": "ChIJabc",
    }
    out = normalize(row)
    assert out["name"] == "Pizzaria do Zé"
    assert out["rating"] == 4.5
    assert out["reviews"] == 30
    assert "place_id:ChIJabc" in out["maps_url"]
    assert out["phone"] == "11988887777"


def test_normalize_sem_dados():
    out = normalize({})
    assert out["name"] == ""
    assert out["maps_url"] == ""
    assert out["whatsapp"] == ""
    assert out["instagram"] == ""


def test_normalize_website_social_vira_vazio():
    out = normalize({"name": "Loja", "website": "https://www.instagram.com/loja/"})
    assert out["website"] == ""