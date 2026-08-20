"""Lume — scraping local do Google Maps com fallback para o Apify."""

import io
import os
import re
import threading
import unicodedata
import uuid
from collections import OrderedDict
from datetime import date

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file

load_dotenv()

import lume.db as db_module
from lume import apify_client
from lume.db import clear_leads, list_leads, save_and_decorate, set_status
from lume.export import COLUMNS, HISTORY_COLUMNS, build_csv, build_xlsx
from lume.scoring import build_stats, score_lead
from lume.scraper import BlockedError, ScraperError

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

db_module.init()

JOBS: OrderedDict = OrderedDict()
JOBS_LOCK = threading.Lock()

HEADLESS = os.environ.get("LUME_HEADLESS", "").strip().lower() in ("1", "true", "yes")

VALID_MODES = ("sem_site", "todos", "com_site")
VALID_SORTS = ("score", "rating", "reviews", "name")


def _as_float(value, default=0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value, default=0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _slug(value: str) -> str:
    """'Pizzarias em São Paulo' -> 'pizzarias-em-sao-paulo' (para nomes de arquivo)."""
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()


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
        "mode": None,
        "error": None,
    }
    with JOBS_LOCK:
        JOBS[job["id"]] = job
        while len(JOBS) > 50:
            JOBS.popitem(last=False)
    return job


def _worker(
    job,
    city,
    category,
    limit,
    district="",
    mode="sem_site",
    min_rating=0.0,
    min_reviews=0,
    sort_by="score",
    com_phone=False,
):
    def progress(stage, current=0, total=0):
        with JOBS_LOCK:
            job["stage"] = stage
            job["current"] = current
            job["total"] = total

    location = f"{district}, {city}" if district else city

    try:
        with JOBS_LOCK:
            job["status"] = "running"
        # Varre mais do que o pedido para sobrar leads após o filtro do modo.
        raw_limit = min(limit + 10, 100)
        leads = run_scrape(category, location, raw_limit, progress=progress, headless=HEADLESS)
        source = "local"
    except BlockedError as exc:
        # Fallback automático para o Apify se configurado.
        if apify_client.is_configured():
            progress("Google bloqueou o scraping local; usando o Apify…")
            try:
                leads = apify_client.search_maps(f"{category} em {location}", limit=limit)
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

    scored = [score_lead(lead, mode) for lead in leads]

    # Modo de busca define o foco: sem site, todos ou só com site.
    if mode == "sem_site":
        scored = [lead for lead in scored if lead["sem_site"]]
    elif mode == "com_site":
        scored = [lead for lead in scored if not lead["sem_site"]]

    # Filtros de qualidade.
    if min_rating > 0:
        scored = [lead for lead in scored if (lead.get("rating") or 0) >= min_rating]
    if min_reviews > 0:
        scored = [lead for lead in scored if (lead.get("reviews") or 0) >= min_reviews]
    if com_phone:
        scored = [lead for lead in scored if (lead.get("phone") or "").strip()]

    # Ordenação.
    if sort_by == "rating":
        scored.sort(key=lambda lead: lead.get("rating") or 0, reverse=True)
    elif sort_by == "reviews":
        scored.sort(key=lambda lead: lead.get("reviews") or 0, reverse=True)
    elif sort_by == "name":
        scored.sort(key=lambda lead: (lead.get("name") or "").casefold())
    else:
        scored.sort(key=lambda lead: lead["score"], reverse=True)

    # Remove duplicados (o Maps repete cards ao rolar). O link do Maps é a
    # chave mais confiável; negócios diferentes com o mesmo nome não colapsam.
    seen = set()
    unique = []
    for lead in scored:
        maps_url = (lead.get("maps_url") or "").strip()
        name = (lead.get("name") or "").strip().casefold()
        key = ("url", maps_url) if maps_url else (("name", name) if name else None)
        if key and key not in seen:
            seen.add(key)
            unique.append(lead)
    scored = unique[:limit]
    # Histórico local: salva leads novos e marca os já prospectados com o status.
    scored = save_and_decorate(city, category, source, scored)
    with JOBS_LOCK:
        job["leads"] = scored
        job["stats"] = build_stats(scored)
        job["source"] = source
        job["mode"] = mode
        job["status"] = "done"


def run_scrape(category, city, limit, progress=None, headless=False):
    """Gancho: importado do scraper por padrão, monkey-patched nos testes."""
    from lume.scraper import run_scrape as _real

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
    district = str(payload.get("district") or "").strip()
    mode = payload.get("mode") or "sem_site"
    sort_by = payload.get("sort_by") or "score"
    min_rating = _as_float(payload.get("min_rating"))
    min_reviews = _as_int(payload.get("min_reviews"))
    com_phone = bool(payload.get("com_phone"))

    if mode not in VALID_MODES:
        mode = "sem_site"
    if sort_by not in VALID_SORTS:
        sort_by = "score"

    try:
        limit = max(1, min(int(payload.get("limit") or 20), 100))
    except (TypeError, ValueError):
        limit = 20

    if not city or not category:
        return jsonify({"error": "Informe a cidade e a categoria."}), 400

    job = _make_job()
    thread = threading.Thread(
        target=_worker,
        args=(job, city, category, limit, district, mode, min_rating, min_reviews, sort_by, com_phone),
        daemon=True,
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
            "mode": job["mode"],
            "error": job["error"],
        }
    return jsonify(snapshot)


def _export_response(fmt, leads, columns, basename):
    if fmt == "csv":
        content = build_csv(leads, columns)
        filename = f"{basename}.csv"
        mimetype = "text/csv; charset=utf-8"
    else:
        content = build_xlsx(leads, columns)
        filename = f"{basename}.xlsx"
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response = send_file(
        io.BytesIO(content),
        as_attachment=True,
        download_name=filename,
        mimetype=mimetype,
    )
    # O frontend baixa via fetch+blob: o nome vem por cabeçalho.
    response.headers["X-Filename"] = filename
    return response


@app.post("/api/export")
def export():
    payload = request.get_json(silent=True) or {}
    fmt = payload.get("format")
    leads = payload.get("leads") or []

    if fmt not in ("csv", "xlsx"):
        return jsonify({"error": "Formato inválido."}), 400

    city = _slug(payload.get("city") or "")
    category = _slug(payload.get("category") or "")
    parts = ["leads"] + [p for p in (category, city) if p] + [date.today().isoformat()]
    return _export_response(fmt, leads, COLUMNS, "-".join(parts))


@app.post("/api/export/history")
def export_history():
    payload = request.get_json(silent=True) or {}
    fmt = payload.get("format")
    if fmt not in ("csv", "xlsx"):
        return jsonify({"error": "Formato inválido."}), 400

    status = (payload.get("status") or "").strip() or None
    leads = list_leads(status=status)
    parts = ["leads", "historico"] + ([_slug(status)] if status else []) + [date.today().isoformat()]
    return _export_response(fmt, leads, HISTORY_COLUMNS, "-".join(parts))


@app.get("/api/leads")
def leads_list():
    status = (request.args.get("status") or "").strip() or None
    search = (request.args.get("search") or "").strip() or None
    return jsonify(list_leads(status=status, search=search))


@app.post("/api/leads/<int:lead_id>/status")
def lead_status(lead_id):
    payload = request.get_json(silent=True) or {}
    status = str(payload.get("status") or "").strip()
    try:
        set_status(lead_id, status)
    except ValueError:
        return jsonify({"error": "Status inválido."}), 400
    return jsonify({"ok": True})


@app.post("/api/leads/clear")
def leads_clear():
    cleared = clear_leads()
    return jsonify({"ok": True, "cleared": cleared})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)