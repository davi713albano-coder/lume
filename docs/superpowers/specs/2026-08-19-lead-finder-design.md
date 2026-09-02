# Design — Lead Finder Web (Farol)

Data: 2026-08-19

> **Documento histórico.** É a spec original e não descreve mais o estado atual:
> o app virou **Lume**, o pacote é `lume/` (não `leadfinder/`), a fonte primária
> é scraping local com Playwright (o Apify ficou como fallback, e o Outscraper
> saiu de cena) e `POST /api/search` devolve `job_id` com polling em vez de
> retornar `{leads, stats}` na hora. Vale como registro de decisão, não como
> referência de implementação.

## Visão geral

App web local que busca negócios no Google Maps via API do Outscraper,
detecta quem não tem site, calcula um score de qualidade e mostra tudo numa
tabela exportável (CSV/Excel). Roda localmente (Flask) e é hospedável no
Vercel.

## Decisões acordadas com o usuário

- Fonte de dados: **Apify** (actor `s-r/free-google-maps-scraper`), plano
  grátis US$ 5/mês sem cartão de crédito.
- Forma de uso: **interface web simples** (localhost).
- Campos de cada lead: detecção de site (sim/não + link), telefone,
  WhatsApp, link do perfil Maps, endereço completo, nota e nº de avaliações.
- Priorização: **score automático** (sem site + nota alta + muitas avaliações
  = topo da lista).
- Tecnologia: **Flask (Python)** com suporte a hospedagem no **Vercel**.

## Arquitetura

```
lead-finder/
├── app.py                  # Flask: rotas + API
├── api/index.py            # entrypoint do Vercel
├── leadfinder/
│   ├── __init__.py
│   ├── apify_client.py            # chamada à API do Apify (Google Maps)
│   ├── scoring.py                 # cálculo do score de lead
│   └── export.py                  # geração de CSV/XLSX
├── templates/index.html    # interface (form + tabela + export)
├── static/app.js           # lógica do frontend
├── static/style.css
├── requirements.txt        # flask, requests, openpyxl, python-dotenv
├── vercel.json             # config de deploy
├── .env.example            # APIFY_TOKEN=
└── iniciar.bat             # atalho do Windows para rodar localmente
```

## Fluxo de dados

1. Usuário informa cidade + categoria + quantidade e clica em "Buscar".
2. Frontend faz `POST /api/search` com esses parâmetros.
3. Flask roda o actor do Apify com a query `"{categoria} em {cidade}"`.
4. O Apify retorna JSON com nome, telefone, site, nota, nº de avaliações e
   endereço (dados públicos do Google Maps).
5. `scoring.py` calcula o score:

   - **+40 pts** se NÃO tem site (filtro principal).
   - **+30 pts** pela nota (proporcional: nota 5,0 → 30 pts).
   - **+30 pts** pelas avaliações (logarítmico: 5 aval. ≈ 11 pts,
     500 aval. ≈ 30 pts).

6. Leads ordenados do maior para o menor score.
7. Tabela renderizada + botões de exportação.

## API

- `GET /` → página principal.
- `POST /api/search` → corpo `{city, category, limit}` →
  `{leads: [...], stats: {...}}`.
- `POST /api/export` → corpo `{format: "csv"|"xlsx", leads: [...]}` →
  arquivo para download.

## Interface

- Header com identidade "Farol" e aviso de crédito grátis do Apify.
- Card de busca: cidade, categoria, quantidade (10/20/50/100), botão.
- Chips de estatísticas: total, sem site, com telefone, nota média.
- Filtros: busca por texto, "só quem não tem site", "só com telefone".
- Tabela ordenada por score com colunas: Score | Nome | Sem site? | Site |
  Telefone | WhatsApp | Nota | Avaliações | Endereço | Link Maps
  (WhatsApp fica vazio — o Apify não fornece esse dado no actor usado).
- Exportação CSV e Excel.
- Estados de erro: API key ausente, cota esgotada, sem resultados, timeout.

## Vercel

- `vercel.json` com runtime Python apontando para `api/index.py`.
- Token do Apify como variável de ambiente (`APIFY_TOKEN`), nunca no código.
- `api/index.py` reexporta a app Flask.

## Testes

- Unitário do `scoring.py` (com/sem site, notas altas/baixas, avaliações).
- Endpoint `/api/search` com resposta mockada do Apify.
- Teste manual com o token real.