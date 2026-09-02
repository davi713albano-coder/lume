"""DOM real: prova que o painel lido é o do negócio certo.

Roda um Chromium de verdade contra um HTML que imita a estrutura do Google
Maps — dois `div[role="main"]` (lista de resultados e painel do lugar) mais um
painel antigo que o Maps deixa montado. Era exatamente esse arranjo que fazia o
scraper repetir Instagram/telefone de outro negócio.

Pula se o navegador do Playwright não estiver instalado.
"""

import asyncio

import pytest

from lume import scraper

FAKE_MAPS = """
<!doctype html>
<html><body>
  <!-- Lista de resultados: no Maps ela também é role="main". -->
  <div role="main" aria-label="Resultados para pizzarias">
    <h1>Resultados</h1>
    <div role="feed">
      <div role="article"><a href="/maps/place/a">Pizzaria A</a></div>
      <div role="article"><a href="/maps/place/b">Pizzaria B</a></div>
    </div>
  </div>

  <!-- Painel de um negócio já fechado, ainda no DOM. -->
  <div role="main" aria-label="Pizzaria Anterior" style="display:none">
    <h1>Pizzaria Anterior</h1>
    <a data-item-id="authority" href="https://www.instagram.com/pizzaria_anterior/">Site</a>
    <button data-item-id="phone:tel:+5511911111111">(11) 91111-1111</button>
  </div>

  <!-- Painel aberto agora. -->
  <div role="main" aria-label="Pizzaria do Ze">
    <h1>Pizzaria do Zé</h1>
    <a data-item-id="authority" href="https://www.instagram.com/pizzariadoze/">Site</a>
    <button data-item-id="phone:tel:+5511988887777">(11) 98888-7777</button>
    <div aria-label="Pessoas também pesquisam por">
      <a href="https://www.instagram.com/outro_negocio/">Outro Negócio</a>
    </div>
  </div>
</body></html>
"""


async def _with_page(callback):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            await page.set_content(FAKE_MAPS)
            return await callback(page)
        finally:
            await browser.close()


def _run(callback):
    try:
        return asyncio.run(_with_page(callback))
    except Exception as exc:  # navegador ausente não é falha de código
        if "Executable doesn't exist" in str(exc) or "playwright install" in str(exc):
            pytest.skip("Chromium do Playwright não instalado")
        raise


def test_le_o_painel_do_negocio_aberto():
    async def read(page):
        panel = scraper._place_panel(page)
        return await scraper._panel_title(panel), await scraper._read_details(panel)

    title, details = _run(read)

    assert title == "Pizzaria do Zé"
    assert scraper.names_match(title, "Pizzaria do Zé")
    # Nada do painel antigo nem do bloco "pessoas também pesquisam por".
    assert details["instagram"] == "https://www.instagram.com/pizzariadoze/"
    assert details["phone"] == "11988887777"
    assert details["whatsapp"] == "11988887777"
    assert details["website"] == ""  # Instagram não conta como site


def test_seletor_antigo_pegava_o_painel_errado():
    """Documenta o bug: role="main" solto + qualquer <a> de Instagram."""

    async def read(page):
        antigo = page.locator('div[role="main"]').locator(
            'a[href*="instagram.com"], a[href*="instagr.am"]'
        ).first
        return await antigo.get_attribute("href")

    href = _run(read)
    assert "pizzaria_anterior" in href  # Instagram de outro negócio
