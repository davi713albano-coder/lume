"""Motor de scraping local do Google Maps com Playwright."""

import asyncio
import random
import re
from urllib.parse import quote_plus

from lume.phones import normalize_phone
from lume.social import is_social_url
from lume.stealth import STEALTH_SCRIPT, detect_block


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


def normalize_instagram(value) -> str:
    """'https://www.instagram.com/pizzariadoze/?igsh=abc' | '@pizzariadoze' -> 'https://www.instagram.com/pizzariadoze/'

    Links de post/reel (não são perfil) retornam ''.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("@"):
        text = "instagram.com/" + text[1:]
    text = text.lower().replace("mobile.", "").replace("www.", "")
    match = re.search(r"(?:instagram\.com|instagr\.am)/([a-zA-Z0-9_.]+)", text)
    if not match:
        return ""
    handle = match.group(1)
    if handle in (
        "p", "reel", "tv", "stories", "explore", "share", "accounts",
        "direct", "discover", "oembed", "embeds", "blog",
    ):
        return ""
    return f"https://www.instagram.com/{handle}/"


def normalize_card(card: dict) -> dict:
    return {
        "name": (card.get("name") or "").strip(),
        "rating": parse_rating(card.get("rating")),
        "reviews": parse_reviews(card.get("reviews")),
        "address": (card.get("address") or "").strip(),
        "maps_url": (card.get("href") or "").strip(),
        "phone": normalize_phone(card.get("phone")),
        "website": "",
        "instagram": "",
    }


async def _detail_signature(panel) -> str:
    """Fingerprint dos detalhes visíveis no painel (telefone/site/instagram).

    Usado para saber se o painel já trocou de negócio após o clique.
    """
    tel = await panel.locator('a[href^="tel:"]').evaluate_all(
        "els => els.map(e => e.getAttribute('href') || '')"
    )
    auth = await panel.locator(
        'a[data-item-id="authority"], a[data-attrid="website"]'
    ).evaluate_all("els => els.map(e => e.getAttribute('href') || '')")
    insta = await panel.locator(
        'a[href*="instagram.com"], a[href*="instagr.am"]'
    ).evaluate_all("els => els.map(e => e.getAttribute('href') || '')")
    return "||".join(
        [",".join(sorted(set(x))) for x in (tel, auth, insta)]
    )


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

        # Handler de consentimento: se um dialog aparecer, aceita.
        await page.add_locator_handler(
            page.get_by_role("button", name=re.compile(r"aceitar tudo|concordo|aceito", re.IGNORECASE)),
            lambda: None,
        )

        await report("Abrindo o Google Maps…")
        await page.goto(url, wait_until="domcontentloaded", timeout=45000)

        # Detecção de bloqueio logo na chegada.
        if detect_block(page.url):
            await browser.close()
            raise BlockedError("O Google bloqueou o acesso. Tente novamente mais tarde.")

        feed = page.locator('div[role="feed"]')
        try:
            await feed.wait_for(timeout=25000)
        except Exception:
            page_text = await page.inner_text("body")
            if detect_block(page.url, page_text):
                await browser.close()
                raise BlockedError("O Google bloqueou o acesso. Tente novamente mais tarde.")
            await browser.close()
            raise ScraperError("Não foi possível carregar os resultados do Google Maps.")

        # Scroll com hesitação humana até atingir o limite ou estabilizar.
        await report("Rolando resultados…")
        stable_rounds = 0
        while True:
            await feed.evaluate("el => el.scrollBy(0, 400 + Math.random() * 500)")
            await asyncio.sleep(random.uniform(1.5, 3.5))
            cards = page.locator('div[role="article"]')
            count = await cards.count()
            if count >= limit:
                break
            if count == 0:
                stable_rounds += 1
                if stable_rounds >= 3:
                    break
            else:
                stable_rounds = 0
            await report("Rolando resultados…", min(count, limit), limit)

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

        # Telefone, site e Instagram: clicar em cada card e ler o painel lateral.
        await report("Lendo telefones e sites…", 0, len(leads))
        panel = page.locator('div[role="main"]')
        prev_sig = await _detail_signature(panel)
        for idx, lead in enumerate(leads):
            card = cards.nth(idx)
            # Garante que nenhum dado do lead anterior vaze para o próximo.
            lead["phone"] = ""
            lead["website"] = ""
            lead["instagram"] = ""
            try:
                await card.click()
                await asyncio.sleep(random.uniform(0.8, 1.4))
                # Espera o painel realmente trocar de negócio antes de ler.
                changed = False
                for _ in range(8):
                    await asyncio.sleep(0.6)
                    sig = await _detail_signature(panel)
                    if sig != prev_sig:
                        changed = True
                        prev_sig = sig
                        break
                if not changed:
                    # Painel não trocou: deixa os dados em branco em vez de
                    # copiar os do negócio anterior.
                    await report("Lendo telefones e sites…", idx + 1, len(leads))
                    continue
                phone_el = panel.locator('a[href^="tel:"]').first
                if await phone_el.count():
                    href = await phone_el.get_attribute("href")
                    lead["phone"] = normalize_phone(href.replace("tel:", "").strip()) if href else ""
                site_el = panel.locator('a[data-item-id="authority"]').first
                if await site_el.count():
                    href = await site_el.get_attribute("href") or ""
                    if not is_social_url(href):
                        lead["website"] = href
                else:
                    site_el = panel.locator('a[data-attrid="website"]').first
                    if await site_el.count():
                        href = await site_el.get_attribute("href") or ""
                        if not is_social_url(href):
                            lead["website"] = href
                insta_el = panel.locator('a[href*="instagram.com"], a[href*="instagr.am"]').first
                if await insta_el.count():
                    href = await insta_el.get_attribute("href")
                    lead["instagram"] = normalize_instagram(href) if href else ""
            except Exception:
                pass  # card sem detalhes não derruba a busca
            await report("Lendo telefones e sites…", idx + 1, len(leads))

        await browser.close()

    return leads


def run_scrape(category: str, city: str, limit: int, headless: bool = False, progress=None) -> list[dict]:
    """Wrapper síncrono: roda o loop async numa thread/loop próprio."""
    return asyncio.run(scrape_maps(category, city, limit, headless=headless, progress=progress))