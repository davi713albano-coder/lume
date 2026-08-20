# Lume — Radar de Leads

> Encontre os negócios da sua cidade que **ainda não têm site** — telefone, nota
> e endereço prontos para o primeiro contato.

![Interface do Lume](assets/screenshot.png)

O Lume varre o Google Maps direto do seu computador — **100% gratuito**, via
Playwright com anti-detecção — e entrega **apenas negócios sem site**, ranqueados
por um score de oportunidade. Ferramenta feita para quem vende criação de sites
e quer prospectar na própria cidade.

## Por que o Lume?

Um negócio sem site é um cliente em potencial que você ainda não conhece. O Lume
transforma o Google Maps num radar de prospecção:

- **Filtro por "sem site"** — o coração do produto: nada de perder tempo com quem
  já tem presença digital.
- **129 categorias em 10 grupos** — de móveis planejados a marmitarias, com um
  grupo "Mais recomendados" com os nichos de maior ticket e maior taxa de sem-site.
- **Score de oportunidade** — cada lead é ranqueado de 0 a 100:

| Critério | Peso | Por quê |
| --- | --- | --- |
| Sem site | 40 pts | É o seu cliente-alvo |
| Nota no Maps | 30 pts | Negócio bem avaliado investe em imagem |
| Volume de avaliações | 30 pts | Movimentação = chance de contratar |

- **Contato pronto** — telefone normalizado, link do WhatsApp, Instagram,
  endereço e perfil no Maps, prontos para exportar em CSV ou Excel e partir
  para a ligação.
- **Histórico e follow-up** — cada busca salva os leads num banco local
  (SQLite); você marca o status de cada um (*novo, contatado, recusou, fechou*)
  na tela e o Lume sinaliza na tabela quem você já prospectou — sem contato
  duplicado.

## Como funciona

1. Informe a **cidade** + **tipo de negócio** + quantidade de resultados.
2. Uma janela do Chrome abre no seu computador e o Lume varre o Google Maps com
   comportamento humano: scroll irregular, pausas aleatórias e patches de
   anti-detecção (stealth) para não ser bloqueado.
3. Cada card é clicado para extrair **telefone e site** do painel lateral —
   dados que não vêm na listagem.
4. Os negócios **com site são descartados**; os sem site são ranqueados pelo score
   e exibidos em tempo real na interface.
5. Exporte em **CSV ou Excel** e comece a prospectar.

Se o Google bloquear o scraping local, o Lume troca automaticamente para a API do
[Apify](https://apify.com) como fallback (basta configurar `APIFY_TOKEN`).

## Começando

### Windows (recomendado)

```bat
iniciar.bat
```

O script cria o ambiente virtual, instala as dependências, baixa o Chromium do
Playwright (primeira vez, ~150 MB) e sobe o servidor em
[http://localhost:5000](http://localhost:5000).

### Manual (qualquer sistema)

```bash
pip install -r requirements.txt
playwright install chromium
python app.py
```

### Configuração

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `APIFY_TOKEN` | não | Token do Apify para o fallback quando o Google bloquear. Crie uma conta gratuita em [apify.com](https://apify.com) (Settings → Integrations) e coloque no `.env` |
| `LUME_HEADLESS` | não | `1` roda a busca sem abrir a janela do Chrome (modo oculto) |
| `PORT` | não | Porta do servidor (padrão: `5000`) |
| `LUME_DB` | não | Caminho do banco de histórico (padrão: `lume.db` na raiz do projeto) |

Copie `.env.example` para `.env` para configurar o token.

## API

| Rota | Método | Descrição |
| --- | --- | --- |
| `/` | GET | Interface web |
| `/api/search` | POST | Dispara uma busca `{cidade, categoria, limit}` e retorna `job_id` |
| `/api/search/status?job_id=` | GET | Polling do progresso e resultados |
| `/api/export` | POST | Exporta os leads em `csv` ou `xlsx` |
| `/api/health` | GET | Verificação de saúde |

## Estrutura do projeto

```
lume/
├── app.py                  # API Flask: jobs em memória, polling, filtro sem-site
├── api/index.py            # Entrada para deploy no Vercel (fallback Apify apenas)
├── lume/
│   ├── scraper.py          # Motor Playwright: stealth, scroll humano, extração
│   ├── stealth.py          # Patches anti-detecção + detecção de bloqueio
│   ├── apify_client.py     # Fallback para a API do Apify
│   ├── scoring.py          # Score de oportunidade (sem site 40 / nota 30 / avaliações 30)
│   ├── phones.py           # Normalização de telefones brasileiros
│   ├── db.py               # Histórico SQLite + status de follow-up
│   └── export.py           # Geração de CSV e XLSX
├── templates/index.html    # Interface
├── static/                 # CSS + JS da interface "radar" (OLED + âmbar)
├── assets/screenshot.png   # Screenshot da interface
├── test_*.py               # 28 testes (pytest)
├── requirements.txt
├── vercel.json
└── iniciar.bat             # Inicialização automática no Windows
```

## Testes

```bash
pytest
```

28 testes cobrindo stealth, scraping (parsing de cards), fallback Apify, scoring,
telefones e fluxo completo da API.

## Avisos honestos

- **Dados públicos:** o Lume raspa dados públicos do Google Maps. Confirme sempre
  os dados antes de ligar para o negócio.
- **Limites do Google:** o Maps tem um teto estrutural de ~120 resultados por
  busca e o Google pode bloquear o seu IP após volume alto de buscas. Nesse caso,
  o fallback do Apify (proxy) resolve.
- **Vercel:** o scraping local **não funciona** no Vercel — o deploy só faz
  sentido usando o Apify como motor principal (`api/index.py` já está pronto).