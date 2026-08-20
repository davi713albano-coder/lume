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