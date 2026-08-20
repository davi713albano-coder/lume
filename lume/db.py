"""Persistência local (SQLite): histórico de leads e status de follow-up."""

import os
import sqlite3
from pathlib import Path

DB_PATH = Path(
    os.environ.get("LUME_DB", str(Path(__file__).resolve().parent.parent / "lume.db"))
)

STATUSES = ("novo", "contatado", "recusou", "fechou")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'novo',
    phone TEXT DEFAULT '',
    whatsapp TEXT DEFAULT '',
    instagram TEXT DEFAULT '',
    rating REAL DEFAULT 0,
    reviews INTEGER DEFAULT 0,
    address TEXT DEFAULT '',
    maps_url TEXT DEFAULT '',
    website TEXT DEFAULT '',
    sem_site INTEGER DEFAULT 1,
    score REAL DEFAULT 0,
    city TEXT DEFAULT '',
    category TEXT DEFAULT '',
    source TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_city ON leads(city);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(_SCHEMA)


def _find_existing(conn: sqlite3.Connection, lead: dict):
    maps_url = (lead.get("maps_url") or "").strip()
    if maps_url:
        row = conn.execute(
            "SELECT * FROM leads WHERE maps_url = ?", (maps_url,)
        ).fetchone()
        if row:
            return row
    name = (lead.get("name") or "").strip()
    address = (lead.get("address") or "").strip()
    if name and address:
        row = conn.execute(
            "SELECT * FROM leads WHERE lower(name) = ? AND address = ?",
            (name.casefold(), address),
        ).fetchone()
        if row:
            return row
    if name:
        row = conn.execute(
            "SELECT * FROM leads WHERE lower(name) = ?", (name.casefold(),)
        ).fetchone()
        if row:
            return row
    return None


def _insert(conn: sqlite3.Connection, city: str, category: str, source: str, lead: dict) -> None:
    conn.execute(
        """
        INSERT INTO leads (name, status, phone, whatsapp, instagram, rating,
                           reviews, address, maps_url, website, sem_site, score,
                           city, category, source)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lead.get("name") or "",
            "novo",
            lead.get("phone") or "",
            lead.get("whatsapp") or "",
            lead.get("instagram") or "",
            float(lead.get("rating") or 0),
            int(lead.get("reviews") or 0),
            lead.get("address") or "",
            lead.get("maps_url") or "",
            lead.get("website") or "",
            1 if lead.get("sem_site") else 0,
            float(lead.get("score") or 0),
            city,
            category,
            source,
        ),
    )


def _update_existing(conn: sqlite3.Connection, existing, city: str, category: str, source: str, lead: dict) -> None:
    """Atualiza um lead reencontrado numa busca nova, mantendo o status.

    Nota/avaliações/score vêm sempre da busca mais recente. Campos de contato
    (telefone, WhatsApp, etc.) só sobrescrevem quando a nova busca capturou um
    valor — painel que não carrega deixa o campo em branco e não deve apagar
    um dado já conhecido.
    """
    def keep(field: str) -> str:
        return (lead.get(field) or "").strip() or existing[field]

    # Site vazio = leitura falhou, não "perdeu o site": mantém o anterior.
    website = (lead.get("website") or "").strip()
    if website:
        sem_site = 1 if lead.get("sem_site") else 0
    else:
        website = existing["website"]
        sem_site = existing["sem_site"]

    conn.execute(
        """
        UPDATE leads
        SET phone = ?, whatsapp = ?, instagram = ?, address = ?, maps_url = ?,
            website = ?, sem_site = ?, rating = ?, reviews = ?, score = ?,
            city = ?, category = ?, source = ?
        WHERE id = ?
        """,
        (
            keep("phone"),
            keep("whatsapp"),
            keep("instagram"),
            keep("address"),
            keep("maps_url"),
            website,
            sem_site,
            float(lead.get("rating") or 0),
            int(lead.get("reviews") or 0),
            float(lead.get("score") or 0),
            city,
            category,
            source,
            existing["id"],
        ),
    )


def save_and_decorate(city: str, category: str, source: str, leads: list[dict]) -> list[dict]:
    """Salva leads novos no histórico e marca os já vistos com status anterior.

    Leads reencontrados têm os dados atualizados (status de follow-up mantido).
    Retorna a mesma lista com `lead_id` e `history_status` anexados.
    """
    with get_conn() as conn:
        for lead in leads:
            existing = _find_existing(conn, lead)
            if existing is None:
                _insert(conn, city, category, source, lead)
                existing = _find_existing(conn, lead)
            else:
                _update_existing(conn, existing, city, category, source, lead)
            if existing is not None:
                lead["lead_id"] = existing["id"]
                lead["history_status"] = existing["status"]
    return leads


def list_leads(status: str | None = None, search: str | None = None) -> list[dict]:
    sql = "SELECT * FROM leads"
    params: list = []
    where = []
    if status:
        where.append("status = ?")
        params.append(status)
    if search:
        where.append("(name LIKE ? OR phone LIKE ? OR address LIKE ? OR city LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like, like])
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC, id DESC"
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def set_status(lead_id: int, status: str) -> None:
    if status not in STATUSES:
        raise ValueError(f"Status inválido: {status}")
    with get_conn() as conn:
        conn.execute("UPDATE leads SET status = ? WHERE id = ?", (status, lead_id))


def clear_leads() -> int:
    """Apaga todos os leads do histórico. Retorna quantos foram removidos."""
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM leads")
        return cursor.rowcount