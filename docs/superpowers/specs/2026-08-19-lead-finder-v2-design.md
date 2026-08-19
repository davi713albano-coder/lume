# Design — Farol v2 (scraping local com Playwright + stealth)

Data: 2026-08-19

## Visão geral

Reescrita do Farol para scraping **direto do Google Maps no computador do
usuário**, 100% gratuito, usando Playwright com anti-detecção. Sem depender
de API paga. Fallback automático para o Apify (já validado) quando o Google
bloquear o IP local.

## Por que Playwright (pesquisa 2026)

- Google Maps: dificuldade 4/5 (WAF + reCAPTCHA v3 + rate limit por IP).
  Precisa de browser real — HTML puro retorna quase nada.
- `playwright-stealth` v2.0.3 (abril/2026) é ativamente mantido e é o padrão
  para Python; cobre `navigator.webdriver`, plugins, languages, WebGL.
- Selectors estáveis: `div[role="feed"]`, `div[role="article"]`,
  `a[href*="/maps/place/"]`, `aria-label` — não dependem de classes ofuscadas.
- Limite estrutural de ~120 resultados por busca (não furável por selector;
  mitigar com buscas por bairro/cidade específica).
- Modo **com janela visível** (headed) é bem menos detectado que headless.
- IP residencial próprio aguenta volume pequeno (dezenas/busca, poucas
  buscas/dia); bloqueio → fallback Apify.

## Arquitetura

```
lead-finder-v2/               (C:\Users\davia\Downloads\lead-finder-v2)
├── app.py                    # Flask: rotas, jobs em memória, polling
├── api/index.py              # Vercel (fallback Apify apenas)
├── leadfinder/
│   ├── __init__.py
│   ├── scraper.py            # motor Playwright (async, roda em thread)
│   ├── stealth.py            # patches anti-detecção + consentimento
│   ├── apify_client.py       # fallback (modo async, já validado)
│   ├── scoring.py            # score de lead (inalterado da v1)
│   └── export.py             # CSV/XLSX (inalterado da v1)
├── templates/index.html      # + badge de origem, status em tempo real
├── static/app.js             # + polling de progresso
├── static/style.css          # identidade Farol mantida
├── requirements.txt          # + playwright, playwright-stealth
├── vercel.json
├── .env.example              # APIFY_TOKEN (opcional)
└── iniciar.bat               # + playwright install chromium
```

## Fluxo de dados

1. Usuário envia cidade + categoria + quantidade → `POST /api/search`
   cria um **job** (id) e responde na hora com o id.
2. Thread de fundo executa o scraping:
   - Abre Chromium headed + stealth (UA real, viewport 1920x1080, locale pt-BR,
     `--disable-blink-features=AutomationControlled`).
   - Cookie `SOCS` pré-injetado (aceita consentimento) + handler de overlay.
   - `https://www.google.com/maps/search/{query}?hl=pt-BR&gl=br`.
   - Espera `div[role="feed"]` (timeout 25s → detecta bloqueio).
   - Rola o feed com hesitação humana (scroll 400-900px, pausa 1.5-3.5s,
     ocasionalmente sobe) até o limite ou estabilizar.
   - Extrai cards (`div[role="article"]`): nome, nota, avaliações, endereço,
     link (`a[href*="/maps/place/"]`).
   - Clica em cada card (com delays humanos) e extrai **telefone + site**
     do painel lateral (não vêm no card).
3. Frontend faz polling `GET /api/search/status?id=...` e mostra progresso:
   "Abrindo o Google Maps…", "Rolando resultados (7/20)…", "Lendo telefones
   (12/20)…".
4. Job termina → tabela com score (inalterada) + badge de origem
   ("Scraping local" ou "via Apify").
5. Bloqueio detectado (feed não carrega, `/sorry/`, overlay de captcha):
   se `APIFY_TOKEN` existir, usa fallback automático; senão, erro claro.

## Anti-detecção (stealth.py)

- `playwright-stealth` v2 (biblioteca) como base.
- Extras manuais:
  - `navigator.webdriver → undefined` (não `false`).
  - `window.chrome` completo (`loadTimes`, `csi`, `runtime`, `app`).
  - `navigator.permissions.query` override para notifications.
  - `navigator.plugins` com 3 plugins realistas, `languages = ['pt-BR','pt']`.
- Lançamento com `--disable-blink-features=AutomationControlled`.
- Consentimento: cookie `SOCS` injetado + `addLocatorHandler` para banner
  (aceita via botão "Aceitar tudo" / "Concordo").
- Delays aleatórios e scroll irregular entre ações.
- Detecção de bloqueio: feed ausente em 25s, URL `/sorry/`, ou texto de
  captcha → `BlockedError` → fallback.

## Interface

- Mantém identidade Farol (radar, score, tabela, export).
- Botão de busca mostra progresso em tempo real via polling.
- Badge de origem dos dados (local vs Apify).
- Aviso honesto de limites (volume diário, ~120 resultados/busca).

## Testes

- Unit: `stealth.py` (scripts aplicam), normalização de cards, scoring,
  export.
- Integration: scraper com cards falsos (mock do Playwright) → pipeline.
- Manual real: 1 busca de 10 leads em São Paulo (validar telefone+site).
- Fallback: simular `BlockedError` com e sem `APIFY_TOKEN`.