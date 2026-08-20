# Lume — Radar de Leads

Encontre os negócios da sua cidade que **ainda não têm site** — telefone, nota e
endereço prontos para o primeiro contato.

Lume varre o Google Maps direto do seu computador (100% gratuito, via Playwright
com anti-detecção) e entrega **apenas negócios sem site**, ranqueados por score:
sem site (40 pts) + nota (30) + avaliações (30). Ideal para quem vende criação
de sites e quer prospectar localmente.

## Como funciona

1. Informe cidade + tipo de negócio (129 categorias em 10 grupos)
2. O Lume abre o Google Maps e rola os resultados com comportamento humano
3. Extrai nome, telefone, WhatsApp, nota, avaliações, endereço e perfil Maps
4. Filtra **só quem não tem site** e ranqueia pelo score
5. Exporte em CSV ou Excel

Se o Google bloquear o acesso local, o Lume usa automaticamente o
[Apify](https://apify.com) como fallback (preencha `APIFY_TOKEN` no `.env`).

## Como rodar

- Windows: rode `iniciar.bat` (cria o venv, instala dependências e o Chromium
  do Playwright, e sobe o servidor em `http://localhost:5000`)
- Manual: `pip install -r requirements.txt` + `playwright install chromium` +
  `python app.py`

Opcional: `LUME_HEADLESS=1` roda a busca sem abrir a janela do Chrome.

## Estrutura

- `app.py` — API Flask (jobs em memória, polling, filtro sem-site, export)
- `api/index.py` — entrada para deploy no Vercel (fallback Apify apenas)
- `lume/` — motor Playwright (`scraper.py`), stealth (`stealth.py`),
  fallback Apify (`apify_client.py`), scoring, export e telefones
- `templates/` + `static/` — interface "radar" (OLED + âmbar)
- `test_*.py` — 28 testes (pytest)

## Avisos

- Scraping usa dados públicos do Google Maps; confirme sempre os dados antes
  de ligar. O Google pode bloquear o IP após volume alto de buscas
  (limite estrutural de ~120 resultados por busca).
- O scraping local **não funciona no Vercel** — o deploy só faz sentido com o
  fallback Apify.