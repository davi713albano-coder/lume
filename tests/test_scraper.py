# test_scraper.py
import asyncio
from urllib.parse import quote_plus

import lume.scraper as scraper
from lume.scraper import (
    BlockedError,
    ScraperError,
    build_search_url,
    names_match,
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
    assert out["whatsapp"] == ""


# ---------------------------------------------------------------------------
# Painel de detalhes: nada de um negócio pode vazar para o próximo.
# ---------------------------------------------------------------------------


def test_names_match_tolera_nome_cortado():
    # O card corta nomes longos; o painel mostra o nome completo.
    assert names_match("Pizzaria do Zé - Unidade Centro", "Pizzaria do Zé - Unid")
    assert names_match("Pizzaria do Zé", "PIZZARIA DO ZE")
    assert names_match("Açaí & Cia", "Acai e Cia") is False  # '&' vs 'e' não casa


def test_names_match_recusa_negocio_diferente():
    assert names_match("Barbearia Silva", "Pizzaria do Zé") is False
    assert names_match("", "Pizzaria do Zé") is False
    assert names_match("Pizzaria do Zé", "") is False
    assert names_match(None, None) is False


class _FakeElement:
    """Elemento falso: existe só se receber atributos."""

    def __init__(self, attrs=None, text=None):
        self.attrs = attrs or {}
        self.text = text
        self.exists = attrs is not None or text is not None

    @property
    def first(self):
        return self

    async def count(self):
        return 1 if self.exists else 0

    async def get_attribute(self, name):
        return self.attrs.get(name)

    async def inner_text(self):
        return self.text or ""


class _FakePanel:
    """Painel de detalhes falso: pedaço do seletor -> atributos da linha."""

    def __init__(self, rows=None, title=""):
        self.rows = rows or {}
        self.title = title

    def locator(self, selector):
        if selector == "h1":
            return _FakeElement(text=self.title) if self.title else _FakeElement()
        for needle, attrs in self.rows.items():
            if needle in selector:
                return _FakeElement(attrs)
        return _FakeElement()


def _details(**kwargs):
    return asyncio.run(scraper._read_details(_FakePanel(**kwargs)))


def test_detalhes_site_proprio():
    out = _details(rows={"authority": {"href": "https://pizzaria.com.br"}})
    assert out["website"] == "https://pizzaria.com.br"
    assert out["instagram"] == ""
    assert out["whatsapp"] == ""


def test_detalhes_instagram_no_lugar_do_site():
    # Quem não tem site costuma cadastrar o Instagram como "site".
    out = _details(rows={"authority": {"href": "https://www.instagram.com/pizzariadoze/"}})
    assert out["website"] == ""  # rede social não conta como site
    assert out["instagram"] == "https://www.instagram.com/pizzariadoze/"


def test_detalhes_whatsapp_do_link_do_site():
    out = _details(rows={"authority": {"href": "https://wa.me/5511988887777"}})
    assert out["website"] == ""
    assert out["whatsapp"] == "11988887777"


def test_detalhes_whatsapp_deduzido_do_celular():
    out = _details(rows={"phone:tel:": {"data-item-id": "phone:tel:+5511988887777"}})
    assert out["phone"] == "11988887777"
    assert out["whatsapp"] == "11988887777"


def test_detalhes_fixo_nao_vira_whatsapp():
    out = _details(rows={"phone:tel:": {"data-item-id": "phone:tel:+551132324444"}})
    assert out["phone"] == "1132324444"
    assert out["whatsapp"] == ""


def test_detalhes_ignora_instagram_solto_no_painel():
    """Link fora das linhas de contato é de OUTRO negócio.

    O painel do Maps traz "pessoas também pesquisam por" e resultados da web.
    Ler qualquer <a> de Instagram do painel era a origem do Instagram clonado.
    """
    out = _details(rows={'a[href*="instagram.com"]': {"href": "https://instagram.com/outro_negocio/"}})
    assert out["instagram"] == ""


def test_detalhes_painel_vazio():
    out = _details()
    assert out == {"phone": "", "website": "", "whatsapp": "", "instagram": ""}


def test_espera_painel_recusa_negocio_errado():
    # Painel ainda mostrando o negócio anterior: melhor campo vazio.
    panel = _FakePanel(title="Barbearia Anterior")
    assert asyncio.run(scraper._wait_for_panel(panel, "Pizzaria do Zé", tries=1)) is False


def test_espera_painel_aceita_negocio_certo():
    panel = _FakePanel(title="Pizzaria do Zé - Unidade Centro")
    assert asyncio.run(scraper._wait_for_panel(panel, "Pizzaria do Zé", tries=1)) is True


# ---------------------------------------------------------------------------
# Rolagem do feed: não pode rolar para sempre.
# ---------------------------------------------------------------------------


class _FakeCards:
    """Contagem de cards por rodada de rolagem."""

    def __init__(self, counts=None, growing=False):
        self.counts = list(counts or [])
        self.growing = growing
        self.round = 0

    async def count(self):
        self.round += 1
        if self.growing:
            return self.round
        return self.counts[min(self.round - 1, len(self.counts) - 1)]


class _FakeFeed:
    def __init__(self, ended=False):
        self.ended = ended
        self.scrolls = 0

    def get_by_text(self, _pattern):
        return _FakeElement({"x": "1"}) if self.ended else _FakeElement()

    async def evaluate(self, _script):
        self.scrolls += 1


class _FakePage:
    def __init__(self, cards):
        self.cards = cards

    def locator(self, _selector):
        return self.cards


def _scroll(cards, feed, limit, monkeypatch):
    monkeypatch.setattr(scraper.random, "uniform", lambda a, b: 0)
    asyncio.run(scraper._scroll_feed(_FakePage(cards), feed, limit, _silent))
    return feed.scrolls


async def _silent(*_args, **_kwargs):
    return None


def test_scroll_para_quando_o_feed_estagna(monkeypatch):
    """Cidade com 7 negócios e limite 40: antes isso rolava para sempre."""
    feed = _FakeFeed()
    scrolls = _scroll(_FakeCards([7]), feed, 40, monkeypatch)
    assert scrolls == 3  # três rodadas sem crescer e para


def test_scroll_para_ao_atingir_o_limite(monkeypatch):
    feed = _FakeFeed()
    assert _scroll(_FakeCards([5, 20]), feed, 20, monkeypatch) == 1


def test_scroll_para_no_aviso_de_fim_da_lista(monkeypatch):
    feed = _FakeFeed(ended=True)
    assert _scroll(_FakeCards([3]), feed, 40, monkeypatch) == 0


def test_scroll_respeita_teto_de_rodadas(monkeypatch):
    # Feed que cresce para sempre: o teto duro é a última defesa.
    feed = _FakeFeed()
    scrolls = _scroll(_FakeCards(growing=True), feed, 10_000, monkeypatch)
    assert scrolls == scraper.MAX_SCROLL_ROUNDS