# test_apify_client.py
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


def test_normalize_aproveita_instagram_do_campo_site():
    # Rede social não é site, mas o perfil é contato — antes era descartado.
    out = normalize({"name": "Loja", "website": "https://www.instagram.com/loja/"})
    assert out["instagram"] == "https://www.instagram.com/loja/"


def test_normalize_whatsapp_do_link_e_do_celular():
    out = normalize({"name": "Loja", "website": "https://wa.me/5511988887777"})
    assert out["whatsapp"] == "11988887777"
    assert out["website"] == ""

    out = normalize({"name": "Loja", "phone": "11 98888-7777"})
    assert out["whatsapp"] == "11988887777"

    out = normalize({"name": "Loja", "phone": "11 3232-4444"})
    assert out["whatsapp"] == ""  # fixo não presume WhatsApp