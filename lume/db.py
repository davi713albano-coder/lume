"""Persistência local (SQLite): histórico de leads e status de follow-up."""

import os
import sqlite3
import tempfile
from pathlib import Path


def _default_db_path() -> Path:
    """Caminho do banco: `LUME_DB` se definido, senão a raiz do projeto.

    Em ambiente serverless (Vercel) a raiz é read-only e só o diretório
    temporário aceita escrita — sem esse fallback o `import app` derrubava o
    deploy inteiro, porque `init()` roda no import.
    """
    env = os.environ.get("LUME_DB", "").strip()
    if env:
        return Path(env)
    local = Path(__file__).resolve().parent.parent / "lume.db"
    if os.access(local.parent, os.W_OK):
        return local
    return Path(tempfile.gettempdir()) / "lume.db"


DB_PATH = _default_db_path()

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
CREATE INDEX IF NOT EXISTS idx_leads_maps_url ON leads(maps_url);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(_SCHEMA)


def _escape_like(value: str) -> str:
    """Escapa curingas do LIKE: buscar '50%' não pode casar com tudo."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _find_existing(conn: sqlite3.Connection, lead: dict, city: str = ""):
    """Procura o mesmo negócio no histórico.

    Ordem: link do Maps (identidade real) -> nome + endereço -> nome + cidade,
    esse último só quando o lead veio sem link e sem endereço. Casar apenas por
    nome colapsava rede e franquia: as 12 lojas "Cacau Show" da cidade viravam
    uma única linha no histórico e 11 leads desapareciam.
    """
    maps_url = (lead.get("maps_url") or "").strip()
    if maps_url:
        row = conn.execute(
            "SELECT * FROM leads WHERE maps_url = ?", (maps_url,)
        ).fetchone()
        if row:
            return row

    name = (lead.get("name") or "").strip()
    if not name:
        return None

    address = (lead.get("address") or "").strip()
    if address:
        # Endereço igual é o mesmo negócio. Linha sem endereço (leitura antiga
        # que falhou) também casa, para completar o cadastro em vez de duplicar.
        return conn.execute(
            """
            SELECT * FROM leads
            WHERE lower(name) = ? AND (address = ? OR address = '')
            ORDER BY CASE WHEN address = ? THEN 0 ELSE 1 END, id
            LIMIT 1
            """,
            (name.casefold(), address, address),
        ).fetchone()

    return conn.execute(
        "SELECT * FROM leads WHERE lower(name) = ? AND city = ? AND address = '' LIMIT 1",
        (name.casefold(), city),
    ).fetchone()


def _insert(conn: sqlite3.Connection, city: str, category: str, source: str, lead: dict) -> int:
    cursor = conn.execute(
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
    return int(cursor.lastrowid)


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
            existing = _find_existing(conn, lead, city)
            if existing is None:
                lead["lead_id"] = _insert(conn, city, category, source, lead)
                lead["history_status"] = "novo"
            else:
                _update_existing(conn, existing, city, category, source, lead)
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
        where.append(
            "(name LIKE ? ESCAPE '\\' OR phone LIKE ? ESCAPE '\\'"
            " OR address LIKE ? ESCAPE '\\' OR city LIKE ? ESCAPE '\\')"
        )
        like = f"%{_escape_like(search)}%"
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
