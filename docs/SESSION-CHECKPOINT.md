# SESSION CHECKPOINT — Farol v2

> Salvo em 2026-08-19. Serve para retomar o trabalho em qualquer sessão nova.
> Resumo do que foi feito, decidido e o que falta — tudo commitado em `master`.

## Como rodar o Farol

1. Abrir `C:\Users\davia\Downloads\lead-finder-v2`
2. Rodar `iniciar.bat` (ativa o venv e sobe o servidor)
3. Abrir `http://localhost:5000`
4. Durante a busca, uma janela Chrome abre sozinha (modo "headed"; dá pra mudar
   para headless com a variável `FAROL_HEADLESS=1`)

## O que é o projeto

Farol v2 — buscador de leads locais no Google Maps que entrega **apenas negócios
SEM site** (pra quem vende criação de sites). Scraping local grátis via Playwright
+ stealth, com fallback para API Apify (paga) quando o Google bloquear.

Interface "radar de fósforo": tema OLED preto + âmbar, radar com blips por lead
capturado, ~129 categorias de nicho organizadas em 10 grupos, grupo
"Mais recomendados" no topo (alto ticket + alta chance de não ter site).

## Decisões importantes (não repetir/desfazer sem motivo)

- **Entregar só negócios sem site** — o worker filtra tudo. `sem_site` é o
  coração do produto; falso positivo (classificar negócio como "tem site" quando
  não tem) é o pior erro possível.
- **Selector oficial do site no Maps:** `a[data-item-id="authority"]`.
  O `data-attrid="website"` que estava no plano NÃO existe no Maps atual —
  validação real no DOM mostrou isso. Não voltar para ele.
- **NÃO usar fallback de link genérico** (ex.: pegar qualquer href da ficha):
  pegava links de agenda (trinks.com etc.) e marcava negócio como "tem site".
  Foi removido de propósito. `wa.me`/`wa.link`/`whatsapp.com` também são
  rejeitados como "site".
- **Dedupe por nome (casefold):** o Maps duplica cards ao rolar (ex.:
  "ALPHA CONSTRUTORA" 2x). Sem isso os resultados vinham repetidos.
- **Overscrape:** o worker busca `pedido + 10` cards (máx 100) para depois
  filtrar sem-site e ainda entregar a quantidade pedida. Sem isso, nichos como
  serralherias davam 0 quando o pedido era 5.
- **Construtoras TIradas do topo do "Mais recomendados":** validação real de
  15 construtoras em Campinas mostrou que TODAS têm site. Grandes empresas não
  são o público do Farol.
- **Nicho ideal = pequeno prestador de ticket alto:** móveis planejados,
  piscinas, energia solar, estética, barbearias, dedetização, serralherias,
  fotógrafos, buffets, etc.
- **Vercel/deploy:** o scraping local NÃO funciona no Vercel. Deploy só faz
  sentido com `APIFY_TOKEN` no `.env`. `vercel.json` já está pronto; nada foi
  deployado.
- **Modo headed por padrão** (o usuário gosta de ver a janela abrindo).

## Estado atual

- Tudo commitado em `master`, nada pendente. Último commit: `f924b39`.
- 10 commits ao todo, 23/23 testes passando:
  `test_stealth` (6), `test_scraper` (6), `test_apify_client` (2),
  `test_scoring` (4), `test_app` (5).
- Sem remote configurado.

## Validações reais feitas (IP do usuário)

- Pizzarias São Paulo → 5 leads
- Barbearias Campinas → 4 leads
- Pizzarias Campinas → 5 leads, badge "SEM SITE" correta
- Construtoras Campinas → 15 cruas, **todas com site** (achado que motivou
  reordenação do grupo recomendado)
- Serralherias Campinas (via API) → 3 leads, todos sem-site, sem duplicados,
  source=local (fallback Apify NÃO foi acionado)

## Endpoints da API

- `GET /` — interface
- `POST /api/search` — dispara busca `{categoria, cidade, limit}`
- `GET /api/search/status?job_id=...` — polling do progresso
- `GET /api/export?job_id=...` — CSV/XLSX dos sem-site
- `GET /api/health` — saúde

## Gotchas do ambiente (IMPORTANTE)

- **Porta 5000 presa:** um servidor da v1 antiga insiste em reaparecer na porta
  5000. Sintoma: página abre mas sem `radar-bips`/`progress-panel` e com
  `filter-nosite` no HTML. Matar antes de testar: `Get-Process | Where-Object
  {$_.ProcessName -match 'python|uv'} | Stop-Process -Force` (cuidado pra não
  matar o servidor atual). PIDs já mortos: 11184, 24928.
- **`struct.py` falso em `C:\Users\davia\AppData\Local\Temp\opencode\`:** um
  payload ofuscado de Roblox de 14/08. Quebra `import struct` (erro `module
  'struct' has no attribute 'calcsize'`) quando scripts Python rodam com essa
  pasta no `sys.path`. Não afeta o projeto; só não rodar scripts a partir
  daquela pasta.
- **APIFY_TOKEN:** o `.env` está com `APIFY_TOKEN=` vazio. O token real já foi
  validado na v1 (`apify_api_rw6...`). Se for usar o fallback Apify, preencher
  no `.env`. Mascarar o token em qualquer mensagem de erro.
- **SOCS cookie pré-injetado** no scraper (consentimento do Google):
  `CAESHAgBEhJnd3NfMjAyNjA4MTktMF9SQzEaBmVuIAE`.
- Usuário não-técnico, fala português, sem cartão de crédito. Explicar em
  linguagem simples, sem jargão.

## Trabalho restante / próximos passos possíveis (em ordem)

1. **(Opcional) Testar fallback Apify na v2:** preencher `APIFY_TOKEN` no `.env`
   e forçar o bloqueio (ou usar variável de teste) para ver o modo API
   funcionando. Código herdado da v1, já validado lá, mas não re-testado na v2.
2. **(Opcional) Deploy no Vercel:** só vale a pena se o usuário decidir usar a
   API Apify como motor principal (local não roda lá).
3. **(Opcional) Mais validações reais:** rodar mais cidades/nichos do grupo
   "Mais recomendados" para confirmar taxa de sem-site.
4. **(Opcional) Ajustes finos:** interface, novas categorias, exportar com
   mensagem de WhatsApp pré-preenchida, etc. — conforme feedback do usuário.

## Arquivos principais

- `app.py` — Flask, jobs em memória, polling, filtro sem-site, overscrape, dedupe
- `leadfinder/scraper.py` — motor Playwright (stealth, SOCS, scroll humano,
  extração com `a[data-item-id="authority"]`, `run_scrape`)
- `leadfinder/stealth.py`, `apify_client.py`, `scoring.py`, `export.py`
- `templates/index.html`, `static/app.js`, `static/style.css` — interface radar
- `test_stealth.py`, `test_scraper.py`, `test_apify_client.py`, `test_scoring.py`,
  `test_app.py` — 23 testes verdes
- `requirements.txt`, `.gitignore`, `.env.example`, `iniciar.bat`,
  `vercel.json`, `api/index.py`
- `docs/superpowers/plans/2026-08-19-farol-v2-implementacao.md` — plano executado
- `docs/superpowers/specs/2026-08-19-lead-finder-v2-design.md` — design