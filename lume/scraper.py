"""Motor de scraping local do Google Maps com Playwright."""

import asyncio
import random
import re
import unicodedata
from urllib.parse import quote_plus

from lume.phones import normalize_phone, whatsapp_from_phone, whatsapp_from_url
from lume.social import is_social_url, normalize_instagram
from lume.stealth import STEALTH_SCRIPT, detect_block

# Teto de rodadas de rolagem. O feed do Maps para de crescer muito antes do
# limite pedido quando a cidade não tem tantos negócios — sem esse teto (e sem
# a checagem de estagnação) a busca rolava para sempre e o job nunca terminava.
MAX_SCROLL_ROUNDS = 60

# Aviso de fim de lista que o Maps mostra no rodapé do feed.
FEED_END_PATTERN = re.compile(
    r"chegou ao fim da lista|reached the end of the list", re.IGNORECASE
)

# Botões do banner de consentimento de cookies.
CONSENT_PATTERN = re.compile(
    r"aceitar tudo|aceitar todos|concordo|aceito|accept all|i agree", re.IGNORECASE
)

# Linhas de informação do painel. Só o que tem `data-item-id` é contato do
# próprio negócio; link solto no painel ("pessoas também pesquisam por",
# resultados da web) pertence a OUTRO negócio e não pode virar contato do lead.
INFO_ROW = "[data-item-id]"


class ScraperError(Exception):
    """Erro genérico do scraping."""


class BlockedError(ScraperError):
    """Google bloqueou/detectou o scraping."""


class ConsentError(ScraperError):
    """Não foi possível dispensar o consentimento."""


def build_search_url(category: str, city: str) -> str:
    query = quote_plus(f"{category} {city}")
    return f"https://www.google.com/maps/search/{query}?hl=pt-BR&gl=br"


def parse_rating(value) -> float:
    """'Avaliação 4,6 de 5 estrelas' | 'Rated 4.5 out of 5 stars' -> 4.6"""
    if not value:
        return 0.0
    match = re.search(r"(\d+[.,]\d+)", str(value))
    if not match:
        return 0.0
    return float(match.group(1).replace(",", "."))


def parse_reviews(value) -> int:
    """'(210)' | '(1.234)' | '(12,3 mil)' -> 210 | 1234 | 12300"""
    if not value:
        return 0
    text = str(value)
    match = re.search(r"\(([\d.,\s]+?)\s*(mil)?\)", text, re.IGNORECASE)
    if not match:
        return 0
    number = match.group(1).replace(".", "").replace(",", ".").strip()
    try:
        parsed = float(number)
    except ValueError:
        return 0
    if match.group(2):
        parsed *= 1000
    return int(parsed)


def normalize_card(card: dict) -> dict:
    return {
        "name": (card.get("name") or "").strip(),
        "rating": parse_rating(card.get("rating")),
        "reviews": parse_reviews(card.get("reviews")),
        "address": (card.get("address") or "").strip(),
        "maps_url": (card.get("href") or "").strip(),
        "phone": normalize_phone(card.get("phone")),
        "website": "",
        "whatsapp": "",
        "instagram": "",
    }


def fold_name(value) -> str:
    """'Pizzaria do Zé — Unidade Centro' -> 'pizzaria do ze unidade centro'."""
    text = (
        unicodedata.normalize("NFKD", str(value or ""))
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def names_match(panel_title, card_name) -> bool:
    """Confere se o painel aberto é o do negócio esperado.

    O Maps corta nomes longos no card ('Pizzaria do Zé - Unid…'), então
    prefixo conta como igual. Nomes curtos demais não são confiáveis.
    """
    left, right = fold_name(panel_title), fold_name(card_name)
    if len(left) < 3 or len(right) < 3:
        return False
    return left.startswith(right) or right.startswith(left)


def _place_panel(page):
    """Painel de detalhes do lugar: o `role="main"` que não contém o feed.

    O Maps mantém a lista de resultados (e painéis já abertos) montados no DOM.
    Um seletor solto em `div[role="main"]` casava com o container errado e
    repetia telefone/Instagram de outro negócio — era o "Instagram clonado".
    """
    return (
        page.locator('div[role="main"]')
        .filter(has_not=page.locator('div[role="feed"]'))
        .last
    )


async def _first_attr(scope, selector: str, attribute: str = "href") -> str:
    """Primeiro atributo casado dentro do escopo; '' quando não existe."""
    try:
        element = scope.locator(selector).first
        if await element.count():
            return (await element.get_attribute(attribute)) or ""
    except Exception:
        return ""
    return ""


async def _panel_title(panel) -> str:
    """Nome do negócio no topo do painel de detalhes."""
    try:
        heading = panel.locator("h1").first
        if await heading.count():
            return (await heading.inner_text()).strip()
    except Exception:
        return ""
    return ""


async def _wait_for_panel(panel, expected_name: str, tries: int = 10) -> bool:
    """Espera o painel abrir NO negócio esperado.

    Antes a troca de painel era detectada por um "fingerprint" de
    telefone/site: quando o painel demorava a carregar, o scraper lia o painel
    anterior e copiava o contato do negócio errado. Conferir o título é
    determinístico — e, se não bater, é melhor devolver campo vazio do que
    campo de outro negócio.
    """
    for _ in range(tries):
        await asyncio.sleep(0.4)
        if names_match(await _panel_title(panel), expected_name):
            return True
    return False


async def _read_details(panel) -> dict:
    """Telefone, site, WhatsApp e Instagram das linhas de contato do painel."""
    details = {"phone": "", "website": "", "whatsapp": "", "instagram": ""}

    # Telefone: no desktop a linha é um button com data-item-id="phone:tel:…";
    # no layout compacto vira um link tel:.
    phone_item = await _first_attr(panel, '[data-item-id^="phone:tel:"]', "data-item-id")
    if phone_item:
        details["phone"] = normalize_phone(phone_item.split("tel:", 1)[-1])
    if not details["phone"]:
        tel = await _first_attr(panel, f'a{INFO_ROW}[href^="tel:"], a[href^="tel:"]')
        details["phone"] = normalize_phone(tel.replace("tel:", ""))

    # Site declarado pelo negócio. Rede social aqui não conta como site — mas
    # é justamente onde mora o Instagram/WhatsApp de quem não tem site.
    authority = await _first_attr(panel, 'a[data-item-id="authority"]')
    if not authority:
        authority = await _first_attr(panel, 'a[data-attrid="website"]')
    if authority:
        details["instagram"] = normalize_instagram(authority)
        details["whatsapp"] = whatsapp_from_url(authority)
        if not is_social_url(authority):
            details["website"] = authority

    if not details["instagram"]:
        insta = await _first_attr(
            panel,
            f'a{INFO_ROW}[href*="instagram.com"], a{INFO_ROW}[href*="instagr.am"]',
        )
        details["instagram"] = normalize_instagram(insta)

    if not details["whatsapp"]:
        details["whatsapp"] = whatsapp_from_phone(details["phone"])

    return details


async def _open_card(page, cards, idx: int, lead: dict) -> None:
    """Abre o card do lead.

    Clica pelo link exato do Maps quando existe: o índice do feed passa a
    apontar para outro negócio sempre que o Maps re-renderiza a lista.
    """
    maps_url = (lead.get("maps_url") or "").replace('"', "")
    if maps_url:
        link = page.locator(f'a[href="{maps_url}"]').first
        if await link.count():
            await link.click(timeout=8000)
            return
    await cards.nth(idx).click(timeout=8000)


async def _scroll_feed(page, feed, limit: int, report) -> None:
    """Rola o feed até juntar `limit` cards, o Maps acabar ou estagnar."""
    cards = page.locator('div[role="article"]')
    last_count = 0
    stagnant = 0

    for _ in range(MAX_SCROLL_ROUNDS):
        count = await cards.count()
        await report("Rolando resultados…", min(count, limit), limit)
        if count >= limit:
            return
        if await feed.get_by_text(FEED_END_PATTERN).count():
            return
        if count > last_count:
            last_count = count
            stagnant = 0
        else:
            # Feed parou de crescer: a cidade não tem mais negócios na
            # categoria. Sem isso a busca ficava presa em "Rolando resultados…".
            stagnant += 1
            if stagnant >= 3:
                return
        await feed.evaluate("el => el.scrollBy(0, 400 + Math.random() * 500)")
        await asyncio.sleep(random.uniform(1.5, 3.5))


async def scrape_maps(
    category: str,
    city: str,
    limit: int = 20,
    headless: bool = False,
    progress=None,
) -> list[dict]:
    """Busca negócios no Google Maps via Playwright.

    progress: callable(stage: str, current: int, total: int) opcional.
    """
    from playwright.async_api import async_playwright

    async def report(stage, current=0, total=0):
        if progress:
            progress(stage, current, total)

    leads: list[dict] = []
    url = build_search_url(category, city)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-first-run",
                "--no-service-autorun",
                "--password-store=basic",
            ],
        )
        # try/finally: exceção no meio da varredura não pode deixar um
        # processo do Chromium órfão a cada busca.
        try:
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/126.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1920, "height": 1080},
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
            )
            # Cookie SOCS: marca consentimento aceito (evita o banner).
            await context.add_cookies([
                {
                    "name": "SOCS",
                    "value": "CAESHAgBEhJnd3NfMjAyNjA4MTktMF9SQzEaBmVuIAE",
                    "domain": ".google.com",
                    "path": "/",
                }
            ])
            # Stealth ANTES de qualquer navegação.
            await context.add_init_script(STEALTH_SCRIPT)

            page = await context.new_page()

            consent_button = page.get_by_role("button", name=CONSENT_PATTERN)

            async def accept_consent(locator):
                # O handler antigo era `lambda: None` — registrava o botão e
                # não clicava, então o banner nunca saía da frente.
                try:
                    await locator.click(timeout=3000)
                except Exception:
                    pass

            await page.add_locator_handler(
                consent_button, accept_consent, no_wait_after=True
            )

            await report("Abrindo o Google Maps…")
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)

            # Detecção de bloqueio logo na chegada.
            if detect_block(page.url):
                raise BlockedError(
                    "O Google bloqueou o acesso. Tente novamente mais tarde."
                )

            feed = page.locator('div[role="feed"]')
            try:
                await feed.wait_for(timeout=25000)
            except Exception:
                page_text = await page.inner_text("body")
                if detect_block(page.url, page_text):
                    raise BlockedError(
                        "O Google bloqueou o acesso. Tente novamente mais tarde."
                    )
                if await consent_button.count():
                    raise ConsentError(
                        "O Google pediu consentimento de cookies e não foi possível "
                        "aceitar automaticamente. Rode com LUME_HEADLESS desligado e "
                        "aceite na janela do Chrome."
                    )
                raise ScraperError(
                    "Não foi possível carregar os resultados do Google Maps."
                )

            # Scroll com hesitação humana até atingir o limite ou estabilizar.
            await report("Rolando resultados…")
            await _scroll_feed(page, feed, limit, report)

            # Extração dos cards visíveis.
            cards = page.locator('div[role="article"]')
            total = min(await cards.count(), limit)
            await report("Lendo resultados…", 0, total)
            for i in range(total):
                card = cards.nth(i)
                try:
                    name_el = card.locator("div.fontHeadlineSmall").first
                    name = await name_el.inner_text() if await name_el.count() else ""
                except Exception:
                    name = ""
                try:
                    rating_el = card.locator('span[role="img"]').first
                    rating = await rating_el.get_attribute("aria-label") if await rating_el.count() else None
                except Exception:
                    rating = None
                try:
                    review_el = card.locator("span.fontBodyMedium").nth(1)
                    reviews = await review_el.inner_text() if await review_el.count() else None
                except Exception:
                    reviews = None
                try:
                    address_el = card.locator("div.fontBodyMedium").nth(1)
                    address = await address_el.inner_text() if await address_el.count() else None
                except Exception:
                    address = None
                try:
                    link_el = card.locator('a[href*="/maps/place/"]').first
                    href = await link_el.get_attribute("href") if await link_el.count() else None
                except Exception:
                    href = None

                lead = normalize_card({
                    "name": name,
                    "rating": rating,
                    "reviews": reviews,
                    "address": address,
                    "href": href,
                })
                if lead["name"]:
                    leads.append(lead)
                await report("Lendo resultados…", i + 1, total)

            # Contato: clicar em cada card e ler o painel lateral.
            await report("Lendo telefones e sites…", 0, len(leads))
            panel = _place_panel(page)
            for idx, lead in enumerate(leads):
                # Nada do lead anterior pode sobrar aqui.
                lead.update({"phone": "", "website": "", "whatsapp": "", "instagram": ""})
                try:
                    await _open_card(page, cards, idx, lead)
                    await asyncio.sleep(random.uniform(0.6, 1.2))
                    if await _wait_for_panel(panel, lead["name"]):
                        lead.update(await _read_details(panel))
                except Exception:
                    pass  # card sem detalhes não derruba a busca
                await report("Lendo telefones e sites…", idx + 1, len(leads))
        finally:
            await browser.close()

    return leads


def run_scrape(category: str, city: str, limit: int, headless: bool = False, progress=None) -> list[dict]:
    """Wrapper síncrono: roda o loop async numa thread/loop próprio."""
    return asyncio.run(scrape_maps(category, city, limit, headless=headless, progress=progress))
