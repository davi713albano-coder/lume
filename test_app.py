# test_app.py
import os
import sys
import tempfile
import threading
import time

os.environ["LUME_DB"] = os.path.join(tempfile.gettempdir(), "lume_test_app.db")
if os.path.exists(os.environ["LUME_DB"]):
    os.remove(os.environ["LUME_DB"])
sys.path.insert(0, ".")

import app as app_mod
from lume.scraper import BlockedError


def fake_scrape(category, city, limit, progress=None, headless=False):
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
    assert r.status_code == 200 and b"LUME" in r.data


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
    def blocked(category, city, limit, progress=None, headless=False):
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


def test_limpar_historico():
    import lume.db as db

    db.save_and_decorate("Campinas", "barbearias", "local", [{"name": "X", "maps_url": "https://maps/clear1", "sem_site": True, "score": 50}])
    before = len(db.list_leads())
    assert before >= 1
    r = client.post("/api/leads/clear")
    assert r.status_code == 200 and r.get_json()["ok"] is True
    assert r.get_json()["cleared"] == before
    assert db.list_leads() == []


MIXED_LEADS = [
    {"name": "Pizzaria Sem Site", "website": "", "phone": "11 91234-5678",
     "whatsapp": "", "rating": 4.2, "reviews": 120, "address": "Rua A",
     "maps_url": "https://maps/mixed1"},
    {"name": "Pizza Com Site", "website": "https://pizzacomsite.com.br",
     "phone": "11 98765-4321", "whatsapp": "", "rating": 4.9, "reviews": 800,
     "address": "Rua B", "maps_url": "https://maps/mixed2"},
    {"name": "Pizza Sem Telefone", "website": "https://semtelefone.com.br",
     "phone": "", "whatsapp": "", "rating": 3.1, "reviews": 8,
     "address": "Rua C", "maps_url": "https://maps/mixed3"},
    {"name": "Pizzaria Antiga", "website": "", "phone": "11 90000-1111",
     "whatsapp": "", "rating": 4.5, "reviews": 60, "address": "Rua D",
     "maps_url": "https://maps/mixed4"},
]


def _mixed_scrape(category, city, limit, progress=None, headless=False):
    return MIXED_LEADS


def _run_search(scrape=None, **kwargs):
    app_mod.run_scrape = scrape or _mixed_scrape
    payload = {"city": "São Paulo", "category": "pizzarias", "limit": 10, **kwargs}
    r = client.post("/api/search", json=payload)
    assert r.status_code == 200
    job_id = r.get_json()["job_id"]
    deadline = time.time() + 15
    result = None
    while time.time() < deadline:
        s = client.get(f"/api/search/status?job_id={job_id}").get_json()
        if s["status"] in ("done", "error"):
            result = s
            break
        time.sleep(0.3)
    assert result and result["status"] == "done"
    return result


def test_modo_sem_site():
    result = _run_search(mode="sem_site")
    names = [lead["name"] for lead in result["leads"]]
    assert names == ["Pizzaria Sem Site", "Pizzaria Antiga"]
    assert all(lead["sem_site"] for lead in result["leads"])


def test_modo_todos():
    result = _run_search(mode="todos")
    assert len(result["leads"]) == 4
    # Sem site ainda tem bônus no modo todos, mas todos aparecem.
    assert any(lead["sem_site"] for lead in result["leads"])
    assert any(not lead["sem_site"] for lead in result["leads"])


def test_modo_com_site():
    result = _run_search(mode="com_site")
    names = [lead["name"] for lead in result["leads"]]
    # Pizza Com Site tem melhor nota + mais avaliações que Pizza Sem Telefone.
    assert names == ["Pizza Com Site", "Pizza Sem Telefone"]
    assert all(not lead["sem_site"] for lead in result["leads"])


def test_filtro_nota_minima():
    result = _run_search(mode="todos", min_rating=4.0)
    names = [lead["name"] for lead in result["leads"]]
    assert set(names) == {"Pizza Com Site", "Pizzaria Sem Site", "Pizzaria Antiga"}


def test_filtro_avaliacoes_minimas():
    result = _run_search(mode="todos", min_reviews=100)
    names = [lead["name"] for lead in result["leads"]]
    assert set(names) == {"Pizza Com Site", "Pizzaria Sem Site"}


def test_filtro_com_telefone():
    result = _run_search(mode="todos", com_phone=True)
    names = [lead["name"] for lead in result["leads"]]
    assert set(names) == {"Pizza Com Site", "Pizzaria Sem Site", "Pizzaria Antiga"}
    assert all((lead.get("phone") or "").strip() for lead in result["leads"])


def test_ordenacao_por_nome():
    result = _run_search(mode="todos", sort_by="name")
    names = [lead["name"] for lead in result["leads"]]
    assert names == sorted(names, key=str.casefold)


def test_ordenacao_por_nota():
    result = _run_search(mode="todos", sort_by="rating")
    ratings = [lead["rating"] for lead in result["leads"]]
    assert ratings == sorted(ratings, reverse=True)


def test_district_entra_na_localizacao():
    calls = []

    def capturing_scrape(category, city, limit, progress=None, headless=False):
        calls.append((category, city))
        return MIXED_LEADS

    app_mod.run_scrape = capturing_scrape
    payload = {"city": "São Paulo", "category": "pizzarias", "district": "Pinheiros", "limit": 10}
    r = client.post("/api/search", json=payload)
    job_id = r.get_json()["job_id"]
    deadline = time.time() + 15
    while time.time() < deadline:
        s = client.get(f"/api/search/status?job_id={job_id}").get_json()
        if s["status"] in ("done", "error"):
            break
        time.sleep(0.3)
    assert calls == [("pizzarias", "Pinheiros, São Paulo")]


def test_modo_invalido_cai_no_padrao():
    result = _run_search(mode="hackeado")
    assert result["mode"] == "sem_site"
    assert all(lead["sem_site"] for lead in result["leads"])


def test_export_csv_post():
    r = client.post("/api/export", json={
        "format": "csv",
        "leads": [{"name": "Pizzaria do Zé", "score": 80, "sem_site": True}],
        "city": "São Paulo",
        "category": "pizzarias",
    })
    assert r.status_code == 200
    assert r.headers["Content-Type"].startswith("text/csv")
    assert r.headers["X-Filename"].startswith("leads-pizzarias-sao-paulo-")
    assert r.headers["X-Filename"].endswith(".csv")
    assert "Nome" in r.get_data(as_text=True)


def test_export_xlsx_post():
    r = client.post("/api/export", json={
        "format": "xlsx",
        "leads": [{"name": "Pizzaria do Zé", "score": 80, "sem_site": True}],
        "city": "São Paulo",
        "category": "pizzarias",
    })
    assert r.status_code == 200
    assert "spreadsheetml" in r.headers["Content-Type"]
    assert r.headers["X-Filename"].endswith(".xlsx")


def test_export_formato_invalido():
    assert client.post("/api/export", json={"format": "pdf", "leads": []}).status_code == 400
    assert client.post("/api/export/history", json={"format": "pdf"}).status_code == 400


def test_export_historico_csv():
    import lume.db as db

    db.save_and_decorate("São Paulo", "pizzarias", "local", [
        {"name": "Lead do Historico", "maps_url": "https://maps/exp1", "sem_site": True, "score": 55.0}
    ])
    r = client.post("/api/export/history", json={"format": "csv"})
    assert r.status_code == 200
    text = r.get_data(as_text=True)
    assert "Status" in text and "Cidade" in text and "Categoria" in text
    assert "Lead do Historico" in text
    assert r.headers["X-Filename"].startswith("leads-historico-")
    assert r.headers["X-Filename"].endswith(".csv")


def test_export_historico_filtro_status():
    import lume.db as db

    leads = db.save_and_decorate("São Paulo", "pizzarias", "local", [
        {"name": "Lead Fechado", "maps_url": "https://maps/exp2", "sem_site": True, "score": 70.0},
        {"name": "Lead Novo", "maps_url": "https://maps/exp3", "sem_site": True, "score": 60.0},
    ])
    db.set_status(leads[0]["lead_id"], "fechou")

    r = client.post("/api/export/history", json={"format": "csv", "status": "fechou"})
    assert r.status_code == 200
    text = r.get_data(as_text=True)
    assert "Lead Fechado" in text
    assert "Lead Novo" not in text
    assert r.headers["X-Filename"].startswith("leads-historico-fechou-")


def test_dedupe_por_maps_url_mantem_nomes_iguais():
    leads = [
        {"name": "Padaria Pão", "website": "", "phone": "11 90000-0001", "whatsapp": "",
         "rating": 4.0, "reviews": 10, "address": "R1", "maps_url": "https://maps/dup1"},
        {"name": "Padaria Pão", "website": "", "phone": "11 90000-0002", "whatsapp": "",
         "rating": 4.5, "reviews": 20, "address": "R2", "maps_url": "https://maps/dup2"},
        {"name": "Padaria Pão Filial", "website": "", "phone": "11 90000-0003", "whatsapp": "",
         "rating": 4.8, "reviews": 30, "address": "R3", "maps_url": "https://maps/dup1"},
    ]
    result = _run_search(scrape=lambda category, city, limit, progress=None, headless=False: leads, mode="todos")
    urls = [lead["maps_url"] for lead in result["leads"]]
    # Mesmo nome com URLs diferentes são negócios distintos; URL repetida cai.
    assert urls == ["https://maps/dup1", "https://maps/dup2"]