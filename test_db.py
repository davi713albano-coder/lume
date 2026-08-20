# test_db.py
import tempfile
from pathlib import Path

import lume.db as db


def _setup() -> Path:
    tmp = Path(tempfile.mkdtemp()) / "lume_test.db"
    db.DB_PATH = tmp
    db.init()
    return tmp


def _lead(name: str, address: str = "Rua A, 1", maps_url: str = "") -> dict:
    return {
        "name": name,
        "address": address,
        "maps_url": maps_url,
        "phone": "11988887777",
        "whatsapp": "",
        "instagram": "",
        "website": "",
        "sem_site": True,
        "score": 90.0,
        "rating": 4.5,
        "reviews": 10,
    }


def test_save_e_decorate_marca_novo():
    _setup()
    leads = db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia X")])
    assert leads[0]["history_status"] == "novo"
    assert leads[0]["lead_id"] > 0
    assert len(db.list_leads()) == 1


def test_nao_duplica_mesmo_negocio_por_maps_url():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia X", maps_url="https://maps/1")])
    leads = db.save_and_decorate("Sao Paulo", "barbearias", "local", [_lead("Barbearia X", maps_url="https://maps/1")])
    assert leads[0]["history_status"] == "novo"
    assert len(db.list_leads()) == 1


def test_nao_duplica_por_nome_e_endereco():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Y", address="Av. Paulista, 100")])
    leads = db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Y", address="Av. Paulista, 100")])
    assert leads[0]["history_status"] == "novo"
    assert len(db.list_leads()) == 1


def test_set_status_e_filtro():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Z")])
    lead_id = db.list_leads()[0]["id"]
    db.set_status(lead_id, "contatado")
    rows = db.list_leads(status="contatado")
    assert len(rows) == 1 and rows[0]["status"] == "contatado"
    assert db.list_leads(status="novo") == []


def test_set_status_invalido_levanta_erro():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia W")])
    lead_id = db.list_leads()[0]["id"]
    try:
        db.set_status(lead_id, "naosei")
        assert False, "deveria levantar ValueError"
    except ValueError:
        pass


def test_list_leads_search():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia ABC")])
    assert len(db.list_leads(search="abc")) == 1
    assert len(db.list_leads(search="pizzaria")) == 0


def test_clear_leads():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia A"), _lead("Barbearia B")])
    assert len(db.list_leads()) == 2
    cleared = db.clear_leads()
    assert cleared == 2
    assert db.list_leads() == []