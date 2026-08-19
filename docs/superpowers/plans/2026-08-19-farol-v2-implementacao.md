# Farol v2 — Implementação (Playwright + stealth, scraping local)

> **Para agentes:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recomendado) ou superpowers:executing-plans para implementar este plano task por task. Passos usam checkbox (`- [ ]`).

**Goal:** Reescrever o Farol para raspar o Google Maps direto do computador do usuário (grátis) com Playwright + anti-detecção, mantendo a UI existente e o fallback para o Apify.

**Architecture:** Flask mantém a API e a UI; um motor Playwright (async, rodando em thread de fundo) faz o scraping local com stealth; jobs em memória permitem polling de progresso; `BlockedError` aciona fallback automático para o Apify se `APIFY_TOKEN` existir.

**Tech Stack:** Python 3.11, Flask, Playwright, playwright-stealth, openpyxl, python-dotenv, requests.

**Base dir:** `C:\Users\davia\Downloads\lead-finder-v2` (projeto novo; v1 fica intacta como referência).

---

### Task 1: Estrutura do projeto e dependências

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\requirements.txt`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\.gitignore`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\.env.example`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\iniciar.bat`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\__init__.py`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\api\index.py`

- [ ] **Step 1: Criar pastas e git init**

```powershell
New-Item -ItemType Directory -Force -Path "C:\Users\davia\Downloads\lead-finder-v2\leadfinder","C:\Users\davia\Downloads\lead-finder-v2\api","C:\Users\davia\Downloads\lead-finder-v2\templates","C:\Users\davia\Downloads\lead-finder-v2\static","C:\Users\davia\Downloads\lead-finder-v2\docs\superpowers\plans" | Out-Null
git -C "C:\Users\davia\Downloads\lead-finder-v2" init
```

- [ ] **Step 2: Criar requirements.txt**

```
flask>=3.0
playwright>=1.45
playwright-stealth>=2.0.3
requests>=2.31
openpyxl>=3.1
python-dotenv>=1.0
```

- [ ] **Step 3: Criar .gitignore**

```
.venv/
__pycache__/
*.pyc
.env
.vscode/
```

- [ ] **Step 4: Criar .env.example**

```
# Opcional: preencha apenas para o fallback quando o Google bloquear o scraping local.
# Crie conta gratuita em https://apify.com e copie o token em Settings -> Integrations.
APIFY_TOKEN=
```

- [ ] **Step 5: Criar leadfinder/__init__.py**

```python
from leadfinder import scoring
from leadfinder import export
from leadfinder import scraper
from leadfinder import apify_client

__all__ = ["scoring", "export", "scraper", "apify_client"]
```

- [ ] **Step 6: Criar api/index.py**

```python
from app import app

handler = app
```

- [ ] **Step 7: Criar iniciar.bat**

```bat
@echo off
cd /d "%~dp0"

echo === Farol - Radar de Leads (v2, scraping local) ===
echo.

if not exist ".venv" (
    echo [1/4] Criando ambiente virtual...
    python -m venv .venv
)

echo [2/4] Instalando dependencias...
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt

echo [3/4] Instalando Chromium do Playwright (primeira vez ~150MB)...
call .venv\Scripts\playwright.exe install chromium

echo [4/4] Iniciando o servidor...
echo.
echo Abra o navegador em: http://localhost:5000
echo (para parar, feche esta janela)
echo.
python app.py
pause
```

- [ ] **Step 8: Instalar e verificar**

Run: `cd C:\Users\davia\Downloads\lead-finder-v2; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\playwright install chromium`
Expected: pip instala sem erro; playwright baixa o Chromium.

- [ ] **Step 9: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "chore: estrutura do projeto Farol v2"
```

---

### Task 2: stealth.py — patches anti-detecção

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\stealth.py`
- Test: `C:\Users\davia\Downloads\lead-finder-v2\test_stealth.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
# test_stealth.py
import sys
sys.path.insert(0, ".")

from leadfinder.stealth import STEALTH_SCRIPT, BLOCK_PATTERNS, detect_block


def test_stealth_script_cobre_sinais_criticos():
    assert "navigator.webdriver" in STEALTH_SCRIPT
    assert "window.chrome" in STEALTH_SCRIPT
    assert "loadTimes" in STEALTH_SCRIPT
    assert "csi" in STEALTH_SCRIPT
    assert "permissions.query" in STEALTH_SCRIPT
    assert "plugins" in STEALTH_SCRIPT


def test_detect_block_reconhece_sorry():
    assert detect_block("https://www.google.com/sorry/index") is True


def test_detect_block_reconhece_captcha():
    assert detect_block("https://www.google.com/maps/search/teste", "Digite o texto da imagem para ver o mapa") is True


def test_detect_block_feed_ausente_e_bloqueio():
    assert detect_block("https://www.google.com/maps/search/teste", "nossos servidores detectaram tráfego incomum") is True


def test_detect_block_normal_nao_dispara():
    assert detect_block("https://www.google.com/maps/search/pizzarias") is False


def test_block_patterns_existem():
    for pattern in ("sorry", "captcha", "tráfego incomum", "traffic"):
        assert any(p in " ".join(BLOCK_PATTERNS) for p in pattern.split())
```

Run: `.\.venv\Scripts\python -m pytest test_stealth.py -v` → FAIL (módulo não existe)

- [ ] **Step 2: Implementar stealth.py**

```python
"""Anti-detecção para o scraping do Google Maps.

Combina o playwright-stealth (biblioteca) com patches manuais extras.
STEALTH_SCRIPT é aplicado via add_init_script ANTES de qualquer navegação.
"""

STEALTH_SCRIPT = r"""
// 1. navigator.webdriver -> undefined (não false; alguns detectores checam false)
Object.defineProperty(navigator, 'webdriver', {
  get: () => undefined,
  configurable: true,
});

// 2. window.chrome completo (loadTimes e csi são os mais esquecidos)
if (!window.chrome) window.chrome = {};
window.chrome.app = {
  isInstalled: false,
  InstallState: { DISABLED: 'disabled', INSTALLED: 'installed', NOT_INSTALLED: 'not_installed' },
  RunningState: { CANNOT_RUN: 'cannot_run', READY_TO_RUN: 'ready_to_run', RUNNING: 'running' },
};
window.chrome.runtime = {
  OnInstalledReason: { CHROME_UPDATE: 'chrome_update', INSTALL: 'install' },
  OnRestartRequiredReason: { APP_UPDATE: 'app_update' },
  PlatformArch: { ARM: 'arm', X86_32: 'x86-32', X86_64: 'x86-64' },
  PlatformOs: { ANDROID: 'android', LINUX: 'linux', MAC: 'mac', WIN: 'win' },
  id: undefined,
  connect: () => {},
  sendMessage: () => {},
};
window.chrome.loadTimes = function () {
  return {
    requestTime: Date.now() / 1000,
    startLoadTime: Date.now() / 1000,
    commitLoadTime: Date.now() / 1000,
    finishDocumentLoadTime: 0,
    finishLoadTime: 0,
    firstPaintTime: 0,
    firstPaintAfterLoadTime: 0,
    navigationType: 'Other',
    wasFetchedViaSpdy: false,
    wasNpnNegotiated: false,
    npnNegotiatedProtocol: 'unknown',
    wasAlternateProtocolAvailable: false,
    connectionInfo: 'http/1.1',
  };
};
window.chrome.csi = function () {
  return {
    startE: Date.now(),
    onloadT: Date.now(),
    pageT: 3000 + Math.random() * 1000,
    tran: 15,
  };
};

// 3. permissions.query (notifications)
const originalQuery = window.navigator.permissions && window.navigator.permissions.query;
if (window.navigator.permissions && originalQuery) {
  window.navigator.permissions.query = (parameters) =>
    parameters.name === 'notifications'
      ? Promise.resolve({ state: Notification.permission })
      : originalQuery(parameters);
}

// 4. plugins e languages
Object.defineProperty(navigator, 'plugins', {
  get: () => [1, 2, 3, 4, 5],
  configurable: true,
});
Object.defineProperty(navigator, 'languages', {
  get: () => ['pt-BR', 'pt', 'en-US', 'en'],
  configurable: true,
});
"""

BLOCK_PATTERNS = [
    "sorry",
    "/sorry/",
    "captcha",
    "tráfego incomum",
    "traffic",
    "unusual traffic",
    "verificar se você não é um robô",
    "enter the characters",
    "digite os caracteres",
]


def detect_block(url: str, page_text: str = "") -> bool:
    """Detecta bloqueio do Google (URL /sorry/ ou texto de captcha)."""
    lowered_text = (page_text or "").lower()
    return any(pattern in url.lower() or pattern in lowered_text for pattern in BLOCK_PATTERNS)
```

- [ ] **Step 3: Rodar testes e verificar PASS**

Run: `.\.venv\Scripts\python -m pytest test_stealth.py -v`
Expected: 6 passed

- [ ] **Step 4: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: patches de stealth e deteccao de bloqueio"
```

---

### Task 3: scraper.py — busca, scroll e extração de cards

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\scraper.py`
- Test: `C:\Users\davia\Downloads\lead-finder-v2\test_scraper.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
# test_scraper.py
import sys
sys.path.insert(0, ".")

from leadfinder.scraper import (
    BlockedError,
    ScraperError,
    build_search_url,
    normalize_card,
    parse_reviews,
    parse_rating,
)


def test_build_search_url():
    url = build_search_url("pizzarias", "São Paulo")
    assert "google.com/maps/search" in url
    assert "pizzarias" in url
    assert "São Paulo" in url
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
    }
    out = normalize_card(card)
    assert out["name"] == "Pizzaria do Zé"
    assert out["rating"] == 4.8
    assert out["reviews"] == 210
    assert out["address"] == "Av. Paulista, 1000"
    assert out["maps_url"] == "https://www.google.com/maps/place/Pizzaria"


def test_normalize_card_sem_dados():
    out = normalize_card({})
    assert out["name"] == ""
    assert out["rating"] == 0.0
    assert out["reviews"] == 0
    assert out["maps_url"] == ""


def test_excecoes_existem():
    assert issubclass(BlockedError, ScraperError)
```

Run: `.\.venv\Scripts\python -m pytest test_scraper.py -v` → FAIL (módulo não existe)

- [ ] **Step 2: Implementar scraper.py (funções puras + motor async)**

```python
"""Motor de scraping local do Google Maps com Playwright."""

import asyncio
import random
import re
from urllib.parse import quote_plus

from leadfinder.stealth import STEALTH_SCRIPT, detect_block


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
        "phone": "",
        "website": "",
    }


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

        # Telefone e site: clicar em cada card e ler o painel lateral.
        await report("Lendo telefones e sites…", 0, len(leads))
        for idx, lead in enumerate(leads):
            card = cards.nth(idx)
            try:
                await card.click()
                await asyncio.sleep(random.uniform(1.2, 2.2))
                panel = page.locator('div[role="main"]')
                phone_el = panel.locator('a[href^="tel:"]').first
                if await phone_el.count():
                    lead["phone"] = await phone_el.get_attribute("href")
                    lead["phone"] = lead["phone"].replace("tel:", "").strip()
                site_el = panel.locator('a[data-attrid="website"]').first
                if await site_el.count():
                    lead["website"] = await site_el.get_attribute("href") or ""
                # Fallback: procurar link externo no painel.
                if not lead["website"]:
                    for a in await panel.locator("a").all():
                        href = await a.get_attribute("href") or ""
                        if href.startswith("http") and "google.com" not in href and "/maps/" not in href:
                            lead["website"] = href
                            break
            except Exception:
                pass  # card sem detalhes não derruba a busca
            await report("Lendo telefones e sites…", idx + 1, len(leads))

        await browser.close()

    return leads


def run_scrape(category: str, city: str, limit: int, progress=None) -> list[dict]:
    """Wrapper síncrono: roda o loop async numa thread/loop próprio."""
    return asyncio.run(scrape_maps(category, city, limit, progress=progress))
```

- [ ] **Step 3: Rodar testes e verificar PASS**

Run: `.\.venv\Scripts\python -m pytest test_scraper.py -v`
Expected: 6 passed

- [ ] **Step 4: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: motor de scraping Playwright com stealth e scroll humano"
```

---

### Task 4: apify_client.py — fallback (cópia validada da v1)

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\apify_client.py`
- Test: `C:\Users\davia\Downloads\lead-finder-v2\test_apify_client.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
# test_apify_client.py
import sys
sys.path.insert(0, ".")

from leadfinder.apify_client import normalize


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
    assert out["phone"] == "+55 11 98888-7777"


def test_normalize_sem_dados():
    out = normalize({})
    assert out["name"] == ""
    assert out["maps_url"] == ""
    assert out["whatsapp"] == ""
```

Run: `.\.venv\Scripts\python -m pytest test_apify_client.py -v` → FAIL

- [ ] **Step 2: Implementar apify_client.py (modo async, validado na v1)**

```python
"""Fallback: API do Apify (actor s-r/free-google-maps-scraper).

Usado somente quando o scraping local falha/bloqueia E APIFY_TOKEN existe.
"""

import os
import time

import requests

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
    return {
        "name": row.get("name") or "",
        "website": row.get("website") or "",
        "phone": row.get("phone") or "",
        "whatsapp": "",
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
```

- [ ] **Step 3: Rodar testes e verificar PASS**

Run: `.\.venv\Scripts\python -m pytest test_apify_client.py -v`
Expected: 2 passed

- [ ] **Step 4: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: fallback Apify com modo async"
```

---

### Task 5: scoring.py e export.py (copiar da v1 validada)

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\scoring.py`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\leadfinder\export.py`
- Test: `C:\Users\davia\Downloads\lead-finder-v2\test_scoring.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
# test_scoring.py
import sys
sys.path.insert(0, ".")

from leadfinder.scoring import build_stats, score_lead


def test_score_sem_site_nota_alta():
    lead = score_lead({"name": "A", "website": "", "rating": 4.8, "reviews": 150})
    assert lead["sem_site"] is True
    assert lead["score"] > 80


def test_score_com_site_nota_baixa():
    lead = score_lead({"name": "B", "website": "http://x.com", "rating": 3.0, "reviews": 2})
    assert lead["sem_site"] is False
    assert lead["score"] < 40


def test_sem_site_sempre_vence():
    a = score_lead({"website": "", "rating": 4.0, "reviews": 10})
    b = score_lead({"website": "http://x.com", "rating": 5.0, "reviews": 1000})
    assert a["score"] > b["score"]


def test_stats():
    leads = [
        {"sem_site": True, "phone": "1199", "rating": 4.0},
        {"sem_site": False, "phone": "", "rating": 3.0},
    ]
    stats = build_stats(leads)
    assert stats["total"] == 2
    assert stats["sem_site"] == 1
    assert stats["com_phone"] == 1
    assert stats["nota_media"] == 3.5
```

Run: `.\.venv\Scripts\python -m pytest test_scoring.py -v` → FAIL

- [ ] **Step 2: Implementar scoring.py**

```python
"""Cálculo do score de qualidade de um lead e estatísticas agregadas."""

import math

WEIGHT_NO_SITE = 40
WEIGHT_RATING = 30
WEIGHT_REVIEWS = 30


def score_lead(place: dict) -> dict:
    score = 0
    has_site = bool((place.get("website") or "").strip())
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
```

- [ ] **Step 3: Implementar export.py (cópia da v1)**

```python
"""Geração de CSV e Excel a partir da lista de leads."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

COLUMNS = [
    ("score", "Score"),
    ("name", "Nome"),
    ("sem_site", "Sem site?"),
    ("website", "Website"),
    ("phone", "Telefone"),
    ("whatsapp", "WhatsApp"),
    ("rating", "Nota"),
    ("reviews", "Avaliacoes"),
    ("address", "Endereco"),
    ("maps_url", "Link Maps"),
]


def _row(lead: dict) -> list:
    return [
        lead.get(key) if key != "sem_site" else ("Sim" if lead.get(key) else "Nao")
        for key, _ in COLUMNS
    ]


def build_csv(leads: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in COLUMNS])
    for lead in leads:
        writer.writerow(_row(lead))
    return buffer.getvalue().encode("utf-8-sig")


def build_xlsx(leads: list[dict]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Leads"

    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col, (_, label) in enumerate(COLUMNS, start=1):
        cell = sheet.cell(row=1, column=col, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row_idx, lead in enumerate(leads, start=2):
        for col_idx, value in enumerate(_row(lead), start=1):
            sheet.cell(row=row_idx, column=col_idx, value=value)

    widths = [8, 40, 12, 40, 20, 20, 8, 12, 50, 50]
    for idx, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + idx)].width = width

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
```

- [ ] **Step 4: Rodar testes**

Run: `.\.venv\Scripts\python -m pytest test_scoring.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: scoring e export (CSV/XLSX)"
```

---

### Task 6: app.py — jobs em memória, polling e fallback

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\app.py`
- Test: `C:\Users\davia\Downloads\lead-finder-v2\test_app.py`

- [ ] **Step 1: Escrever o teste que falha**

```python
# test_app.py
import sys
import threading
import time
sys.path.insert(0, ".")

import app as app_mod
from leadfinder.scraper import BlockedError


def fake_scrape(category, city, limit, progress=None):
    if progress:
        progress("Abrindo…", 0, 0)
        progress("Rolando…", 3, 10)
    return [
        {"name": "Pizzaria do Zé", "website": "", "phone": "+55 11 98888-7777",
         "whatsapp": "", "rating": 4.9, "reviews": 210,
         "address": "Av. Paulista, 1000", "maps_url": "https://maps/1"},
    ]


app_mod.run_scrape = fake_scrape
app_mod.apify_client.is_configured = lambda: False
client = app_mod.app.test_client()


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.get_json()["ok"] is True


def test_index_serve_pagina():
    r = client.get("/")
    assert r.status_code == 200 and b"FAROL" in r.data


def test_search_cria_job_e_polling():
    r = client.post("/api/search", json={"city": "São Paulo", "category": "pizzarias", "limit": 10})
    assert r.status_code == 200
    job_id = r.get_json()["job_id"]
    assert job_id

    # polling até terminar (thread roda em paralelo)
    deadline = time.time() + 15
    result = None
    while time.time() < deadline:
        s = client.get(f"/api/search/status?job_id={job_id}").get_json()
        if s["status"] in ("done", "error"):
            result = s
            break
        time.sleep(0.3)
    assert result and result["status"] == "done"
    assert len(result["leads"]) == 1
    assert result["source"] == "local"
    assert result["leads"][0]["score"] > 0


def test_search_sem_parametros():
    r = client.post("/api/search", json={})
    assert r.status_code == 400


def test_search_bloqueado_sem_fallback():
    def blocked(category, city, limit, progress=None):
        raise BlockedError("bloqueado")
    app_mod.run_scrape = blocked
    r = client.post("/api/search", json={"city": "X", "category": "Y"})
    job_id = r.get_json()["job_id"]
    deadline = time.time() + 15
    result = None
    while time.time() < deadline:
        s = client.get(f"/api/search/status?job_id={job_id}").get_json()
        if s["status"] in ("done", "error"):
            result = s
            break
        time.sleep(0.3)
    assert result["status"] == "error"
    assert "bloqueou" in result["error"]
```

Run: `.\.venv\Scripts\python -m pytest test_app.py -v` → FAIL (app.py não existe)

- [ ] **Step 2: Implementar app.py**

```python
"""Farol v2 — scraping local do Google Maps com fallback para o Apify."""

import io
import os
import threading
import uuid
from collections import OrderedDict

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file

from leadfinder import apify_client
from leadfinder.export import build_csv, build_xlsx
from leadfinder.scoring import build_stats, score_lead
from leadfinder.scraper import BlockedError, ScraperError

load_dotenv()

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

JOBS: OrderedDict = OrderedDict()
JOBS_LOCK = threading.Lock()

HEADLESS = os.environ.get("FAROL_HEADLESS", "").strip().lower() in ("1", "true", "yes")


def _make_job():
    job = {
        "id": uuid.uuid4().hex[:12],
        "status": "queued",
        "stage": "Na fila…",
        "current": 0,
        "total": 0,
        "leads": [],
        "stats": {},
        "source": None,
        "error": None,
    }
    with JOBS_LOCK:
        JOBS[job["id"]] = job
        while len(JOBS) > 50:
            JOBS.popitem(last=False)
    return job


def _worker(job, city, category, limit):
    def progress(stage, current=0, total=0):
        with JOBS_LOCK:
            job["stage"] = stage
            job["current"] = current
            job["total"] = total

    try:
        with JOBS_LOCK:
            job["status"] = "running"
        leads = run_scrape(category, city, limit, progress=progress, headless=HEADLESS)
        source = "local"
    except BlockedError as exc:
        # Fallback automático para o Apify se configurado.
        if apify_client.is_configured():
            progress("Google bloqueou o scraping local; usando o Apify…")
            try:
                leads = apify_client.search_maps(f"{category} em {city}", limit=limit)
                source = "apify"
            except Exception as exc2:
                with JOBS_LOCK:
                    job["status"] = "error"
                    job["error"] = f"Scraping bloqueado e fallback falhou: {exc2}"
                return
        else:
            with JOBS_LOCK:
                job["status"] = "error"
                job["error"] = (
                    "O Google bloqueou o scraping local. Configure APIFY_TOKEN no "
                    ".env para usar o fallback, ou tente novamente mais tarde."
                )
            return
    except ScraperError as exc:
        with JOBS_LOCK:
            job["status"] = "error"
            job["error"] = str(exc)
        return
    except Exception as exc:  # pragma: no cover
        with JOBS_LOCK:
            job["status"] = "error"
            job["error"] = f"Erro inesperado: {exc}"
        return

    scored = [score_lead(lead) for lead in leads]
    scored.sort(key=lambda lead: lead["score"], reverse=True)
    with JOBS_LOCK:
        job["leads"] = scored
        job["stats"] = build_stats(scored)
        job["source"] = source
        job["status"] = "done"


def run_scrape(category, city, limit, progress=None, headless=False):
    """Gancho: importado do scraper por padrão, monkey-patched nos testes."""
    from leadfinder.scraper import run_scrape as _real

    return _real(category, city, limit, progress=progress, headless=headless)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"ok": True})


@app.post("/api/search")
def search():
    payload = request.get_json(silent=True) or {}
    city = str(payload.get("city") or "").strip()
    category = str(payload.get("category") or "").strip()
    try:
        limit = max(1, min(int(payload.get("limit") or 20), 100))
    except (TypeError, ValueError):
        limit = 20

    if not city or not category:
        return jsonify({"error": "Informe a cidade e a categoria."}), 400

    job = _make_job()
    thread = threading.Thread(
        target=_worker, args=(job, city, category, limit), daemon=True
    )
    thread.start()
    return jsonify({"job_id": job["id"]})


@app.get("/api/search/status")
def search_status():
    job_id = request.args.get("job_id", "")
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return jsonify({"error": "Job não encontrado."}), 404
        snapshot = {
            "status": job["status"],
            "stage": job["stage"],
            "current": job["current"],
            "total": job["total"],
            "leads": job["leads"],
            "stats": job["stats"],
            "source": job["source"],
            "error": job["error"],
        }
    return jsonify(snapshot)


@app.post("/api/export")
def export():
    payload = request.get_json(silent=True) or {}
    fmt = payload.get("format")
    leads = payload.get("leads") or []

    if fmt not in ("csv", "xlsx"):
        return jsonify({"error": "Formato inválido."}), 400

    if fmt == "csv":
        content = build_csv(leads)
        filename = "leads.csv"
        mimetype = "text/csv; charset=utf-8"
    else:
        content = build_xlsx(leads)
        filename = "leads.xlsx"
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    return send_file(
        io.BytesIO(content),
        as_attachment=True,
        download_name=filename,
        mimetype=mimetype,
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
```

- [ ] **Step 3: Rodar testes**

Run: `.\.venv\Scripts\python -m pytest test_app.py -v`
Expected: 5 passed

- [ ] **Step 4: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: jobs em memoria, polling e fallback Apify"
```

---

### Task 7: Interface — progresso em tempo real e badge de origem

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\templates\index.html`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\static\app.js`
- Create: `C:\Users\davia\Downloads\lead-finder-v2\static\style.css`

- [ ] **Step 1: Copiar index.html da v1 e atualizar**

Copiar de `C:\Users\davia\Downloads\lead-finder\templates\index.html` e alterar:

1. Título do card de busca: manter.
2. **Adicionar** abaixo do botão, um painel de progresso (inicialmente hidden):

```html
<div id="progress-panel" class="panel progress-panel" hidden>
  <div class="progress-head">
    <span class="radar-mini" aria-hidden="true"></span>
    <span id="progress-stage" class="progress-stage">Preparando…</span>
  </div>
  <div class="progress-bar"><div id="progress-fill" class="progress-fill"></div></div>
  <p id="progress-detail" class="progress-detail"></p>
  <p class="progress-note">
    Uma janela do Chrome vai abrir no seu computador enquanto a busca roda — é o
    scraping local, 100% gratuito. Não feche essa janela.
  </p>
</div>
```

3. **Adicionar** badge de origem nos stats (no topo da seção results):

```html
<div class="results-head">
  <h2 id="results-title" class="results-title">Resultados</h2>
  <span id="source-badge" class="badge badge-source" hidden></span>
</div>
```

- [ ] **Step 2: Criar static/app.js (baseado na v1 + polling)**

```javascript
(function () {
  "use strict";

  const form = document.getElementById("search-form");
  const searchBtn = document.getElementById("search-btn");
  const searchBtnLabel = document.getElementById("search-btn-label");
  const categorySelect = document.getElementById("category");
  const categoryCustom = document.getElementById("category-custom");
  const alertBox = document.getElementById("alert");
  const results = document.getElementById("results");
  const emptyState = document.getElementById("empty-state");
  const progressPanel = document.getElementById("progress-panel");
  const progressStage = document.getElementById("progress-stage");
  const progressFill = document.getElementById("progress-fill");
  const progressDetail = document.getElementById("progress-detail");
  const sourceBadge = document.getElementById("source-badge");
  const statsBox = document.getElementById("stats");
  const tableBody = document.getElementById("leads-body");
  const tableCount = document.getElementById("table-count");
  const filterText = document.getElementById("filter-text");
  const filterNoSite = document.getElementById("filter-nosite");
  const filterPhone = document.getElementById("filter-phone");
  const exportCsv = document.getElementById("export-csv");
  const exportXlsx = document.getElementById("export-xlsx");

  let leads = [];
  let filtered = [];
  let polling = false;

  const esc = (value) =>
    String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const showAlert = (title, detail) => {
    alertBox.className = "alert alert-error";
    alertBox.innerHTML = `<strong>${esc(title)}</strong>${detail ? esc(detail) : ""}`;
    alertBox.hidden = false;
  };

  const hideAlert = () => {
    alertBox.hidden = true;
  };

  const formatPhone = (value) => {
    const digits = String(value || "").replace(/\D/g, "");
    if (digits.length >= 11) return `(${digits.slice(0, 2)}) ${digits.slice(2, 7)}-${digits.slice(7, 11)}`;
    if (digits.length >= 10) return `(${digits.slice(0, 2)}) ${digits.slice(2, 6)}-${digits.slice(6, 10)}`;
    return String(value || "");
  };

  const scoreBars = (score) => {
    const filled = Math.max(1, Math.min(4, Math.round(score / 25)));
    let bars = "";
    for (let i = 1; i <= 4; i++) bars += `<i class="${i <= filled ? "filled" : ""}"></i>`;
    return `<div class="score-bars">${bars}</div>`;
  };

  const renderStats = () => {
    const stats = {
      total: leads.length,
      sem_site: leads.filter((l) => l.sem_site).length,
      com_phone: leads.filter((l) => (l.phone || "").trim()).length,
      nota_media: leads.length
        ? (leads.reduce((acc, l) => acc + (l.rating || 0), 0) / leads.length).toFixed(1)
        : "0.0",
    };
    statsBox.innerHTML = `
      <div class="stat"><div class="stat-value">${stats.total}</div><div class="stat-label">Leads captados</div></div>
      <div class="stat stat-amber"><div class="stat-value">${stats.sem_site}</div><div class="stat-label">Sem site</div></div>
      <div class="stat stat-green"><div class="stat-value">${stats.com_phone}</div><div class="stat-label">Com telefone</div></div>
      <div class="stat stat-blue"><div class="stat-value">${stats.nota_media}</div><div class="stat-label">Nota média</div></div>
    `;
  };

  const renderTable = () => {
    filtered = leads.filter((lead) => {
      if (filterNoSite.checked && !lead.sem_site) return false;
      if (filterPhone.checked && !(lead.phone || "").trim()) return false;
      const q = filterText.value.trim().toLowerCase();
      if (!q) return true;
      const haystack = `${lead.name} ${lead.address} ${lead.phone}`.toLowerCase();
      return haystack.includes(q);
    });

    tableBody.innerHTML = filtered
      .map((lead) => {
        const website = lead.website || "";
        const whatsapp = (lead.whatsapp || "").trim();
        const rating = lead.rating || 0;
        return `
          <tr>
            <td><div class="score-cell"><span class="score-num">${esc(lead.score)}</span>${scoreBars(lead.score)}</div></td>
            <td><div class="lead-name">${esc(lead.name)}</div></td>
            <td>${lead.sem_site ? '<span class="badge badge-nosite">Sem site</span>' : '<span class="badge badge-hassite">Tem site</span>'}</td>
            <td>${website ? `<a class="link" href="${esc(website)}" target="_blank" rel="noopener">${esc(website.replace(/^https?:\/\//, ""))}</a>` : '<span class="rating-muted">—</span>'}</td>
            <td class="mono">${esc(formatPhone(lead.phone)) || '<span class="rating-muted">—</span>'}</td>
            <td>${whatsapp ? `<span class="badge badge-whats">WhatsApp</span><br/><span class="mono">${esc(formatPhone(whatsapp))}</span>` : '<span class="rating-muted">—</span>'}</td>
            <td>${rating ? `<span class="rating">★ ${esc(rating)}</span>` : '<span class="rating-muted">—</span>'}</td>
            <td class="mono">${esc(lead.reviews ?? "") || '<span class="rating-muted">—</span>'}</td>
            <td><div class="address">${esc(lead.address) || "—"}</div></td>
            <td>${lead.maps_url ? `<a class="link-maps" href="${esc(lead.maps_url)}" target="_blank" rel="noopener">Abrir no Maps ↗</a>` : '<span class="rating-muted">—</span>'}</td>
          </tr>
        `;
      })
      .join("");

    tableCount.textContent = `Mostrando ${filtered.length} de ${leads.length} leads`;
  };

  const setLoading = (loading) => {
    searchBtn.disabled = loading;
    searchBtnLabel.textContent = loading ? "Buscando…" : "Buscar leads";
    if (loading) {
      const spinner = document.createElement("span");
      spinner.className = "spinner";
      searchBtn.prepend(spinner);
    } else {
      const spinner = searchBtn.querySelector(".spinner");
      if (spinner) spinner.remove();
    }
  };

  const updateProgress = (stage, current, total) => {
    progressStage.textContent = stage;
    if (total > 0) {
      const pct = Math.round((current / total) * 100);
      progressFill.style.width = `${Math.max(4, pct)}%`;
      progressDetail.textContent = `${current} de ${total}`;
    }
  };

  const pollJob = async (jobId) => {
    if (polling) return;
    polling = true;
    try {
      while (true) {
        const response = await fetch(`/api/search/status?job_id=${encodeURIComponent(jobId)}`);
        const data = await response.json();
        if (data.status === "running" || data.status === "queued") {
          updateProgress(data.stage, data.current, data.total);
          await new Promise((r) => setTimeout(r, 900));
          continue;
        }
        progressPanel.hidden = true;
        if (data.status === "error") {
          showAlert("Não foi possível buscar os leads", data.error || "Erro desconhecido.");
          return;
        }
        leads = data.leads || [];
        if (leads.length === 0) {
          emptyState.hidden = false;
          return;
        }
        if (data.source === "apify") {
          sourceBadge.textContent = "Dados via Apify (fallback)";
          sourceBadge.hidden = false;
        } else {
          sourceBadge.textContent = "Scraping local";
          sourceBadge.hidden = false;
        }
        renderStats();
        renderTable();
        results.hidden = false;
        results.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
    } catch (err) {
      showAlert("Erro ao acompanhar a busca", err.message);
    } finally {
      polling = false;
    }
  };

  categorySelect.addEventListener("change", () => {
    const isCustom = categorySelect.value === "__outro__";
    categoryCustom.hidden = !isCustom;
    if (isCustom) categoryCustom.focus();
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert();
    results.hidden = true;
    emptyState.hidden = true;
    sourceBadge.hidden = true;

    const isCustom = categorySelect.value === "__outro__";
    const category = (isCustom ? categoryCustom.value : categorySelect.value).trim();
    if (!category) {
      showAlert("Escolha o tipo de negócio", "Selecione uma categoria na lista ou digite uma personalizada.");
      return;
    }

    const payload = {
      city: document.getElementById("city").value.trim(),
      category,
      limit: Number(document.getElementById("limit").value),
    };
    if (!payload.city) {
      showAlert("Informe a cidade", "Digite a cidade para buscar.");
      return;
    }

    setLoading(true);
    progressPanel.hidden = false;
    updateProgress("Preparando…", 0, 0);
    try {
      const response = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Erro inesperado ao iniciar a busca.");
      }
      await pollJob(data.job_id);
    } catch (err) {
      progressPanel.hidden = true;
      showAlert("Não foi possível iniciar a busca", err.message);
    } finally {
      setLoading(false);
    }
  });

  filterText.addEventListener("input", renderTable);
  filterNoSite.addEventListener("change", renderTable);
  filterPhone.addEventListener("change", renderTable);

  const exportLeads = async (format) => {
    if (!filtered.length) return;
    try {
      const response = await fetch("/api/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format, leads: filtered }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || "Falha ao exportar.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = format === "csv" ? "leads.csv" : "leads.xlsx";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      showAlert("Não foi possível exportar", err.message);
    }
  };

  exportCsv.addEventListener("click", () => exportLeads("csv"));
  exportXlsx.addEventListener("click", () => exportLeads("xlsx"));
})();
```

- [ ] **Step 3: Copiar style.css da v1 e adicionar estilos novos**

Copiar `C:\Users\davia\Downloads\lead-finder\static\style.css` e **adicionar** no final:

```css
/* ---- Progresso ---- */

.progress-panel {
  padding: 20px 22px;
  margin-bottom: 28px;
}

.progress-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.radar-mini {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--amber);
  box-shadow: 0 0 0 0 rgba(255, 176, 32, 0.5);
  animation: ping 1.6s ease-out infinite;
}

.progress-stage {
  font-family: var(--font-mono);
  font-size: 13px;
  color: var(--text);
  letter-spacing: 0.03em;
}

.progress-bar {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-2);
  border: 1px solid var(--border-soft);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  width: 4%;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffc145, #ff9d1f);
  transition: width 0.6s ease;
}

.progress-detail {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--muted);
  font-family: var(--font-mono);
}

.progress-note {
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--faint);
}

/* ---- Badge de origem ---- */

.results-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.results-title {
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
}

.badge-source {
  background: var(--surface-2);
  color: var(--green);
  border: 1px solid rgba(52, 211, 153, 0.35);
  font-size: 11.5px;
}
```

- [ ] **Step 4: Verificar página servida**

Run: iniciar servidor e `Invoke-WebRequest http://localhost:5000/` → 200, contém `progress-panel` e `source-badge`.

- [ ] **Step 5: Commit**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "feat: interface com progresso em tempo real e badge de origem"
```

---

### Task 8: vercel.json + teste manual real

**Files:**
- Create: `C:\Users\davia\Downloads\lead-finder-v2\vercel.json`

- [ ] **Step 1: Criar vercel.json**

```json
{
  "version": 2,
  "builds": [
    { "src": "api/index.py", "use": "@vercel/python", "config": { "maxLambdaSize": "20mb" } }
  ],
  "routes": [
    { "src": "/(.*)", "dest": "/api/index.py" }
  ]
}
```

Nota: no Vercel, o scraping local NÃO funciona (sem navegador + IP de datacenter bloqueado). O deploy só serve com `APIFY_TOKEN` configurado — a UI avisa isso via badge de origem.

- [ ] **Step 2: Suíte completa de testes**

Run: `.\.venv\Scripts\python -m pytest test_stealth.py test_scraper.py test_apify_client.py test_scoring.py test_app.py -v`
Expected: 6 + 6 + 2 + 4 + 5 = 23 passed

- [ ] **Step 3: Teste manual real (com seu IP)**

Run: `$env:FAROL_HEADLESS=""; .\.venv\Scripts\python -c "from leadfinder.scraper import run_scrape; leads = run_scrape('pizzarias', 'São Paulo', 5); print(len(leads)); [print(l['name'], '|', l['phone'][:15], '|', (l['website'][:40] or 'SEM SITE'), '|', l['rating']) for l in leads]"`
Expected: 5 leads com nome, telefone e site (janela do Chrome abre durante a busca).

- [ ] **Step 4: Se bloqueado, testar fallback**

Run: `.\.venv\Scripts\python -c "import os; os.environ['APIFY_TOKEN']='SEU_TOKEN'; from leadfinder.apify_client import search_maps; leads = search_maps('barbearias em Campinas', 5); print(len(leads))"`
Expected: 5 leads do Apify.

- [ ] **Step 5: Commit final**

```bash
git -C "C:\Users\davia\Downloads\lead-finder-v2" add -A
git -C "C:\Users\davia\Downloads\lead-finder-v2" commit -m "chore: config Vercel e validacao manual"
```

---

## Critérios de conclusão

- [ ] 23 testes passando
- [ ] Busca manual real retorna leads com telefone + site (scraping local)
- [ ] Fallback Apify funciona quando configurado
- [ ] UI mostra progresso em tempo real e badge de origem
- [ ] `iniciar.bat` instala tudo do zero (venv + deps + Chromium) e sobe o servidor