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


def test_reencontro_atualiza_dados_e_mantem_status():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [
        _lead("Barbearia Nova", maps_url="https://maps/upd1")
    ])
    lead_id = db.list_leads()[0]["id"]
    db.set_status(lead_id, "contatado")

    atualizado = _lead("Barbearia Nova", maps_url="https://maps/upd1")
    atualizado.update({"phone": "11900001111", "rating": 4.9, "reviews": 80, "score": 95.0})
    leads = db.save_and_decorate("Sao Paulo", "barbearias", "apify", [atualizado])

    rows = db.list_leads()
    assert len(rows) == 1  # mesma linha, não duplicou
    row = rows[0]
    assert row["id"] == lead_id
    assert row["phone"] == "11900001111"
    assert row["rating"] == 4.9
    assert row["reviews"] == 80
    assert row["city"] == "Sao Paulo"
    assert row["source"] == "apify"
    assert row["status"] == "contatado"  # follow-up preservado
    assert leads[0]["history_status"] == "contatado"


def test_reencontro_sem_captura_nao_apaga_contato_conhecido():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [
        _lead("Barbearia Full", maps_url="https://maps/upd2")
    ])
    # Nova busca em que o painel não carregou: contato/site vieram vazios.
    vazio = _lead("Barbearia Full", maps_url="https://maps/upd2")
    vazio.update({"phone": "", "website": "", "sem_site": True, "rating": 4.0, "reviews": 5})
    db.save_and_decorate("Campinas", "barbearias", "local", [vazio])

    row = db.list_leads()[0]
    assert row["phone"] == "11988887777"  # dado antigo preservado
    assert row["rating"] == 4.0  # sinais numéricos sempre atualizam
    assert row["sem_site"] == 1


def test_reencontro_com_site_atualiza_sem_site():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [
        _lead("Barbearia Site", maps_url="https://maps/upd3")
    ])
    com_site = _lead("Barbearia Site", maps_url="https://maps/upd3")
    com_site.update({"website": "https://barbeariasite.com.br", "sem_site": False})
    db.save_and_decorate("Campinas", "barbearias", "local", [com_site])

    row = db.list_leads()[0]
    assert row["website"] == "https://barbeariasite.com.br"
    assert row["sem_site"] == 0


def test_rede_com_mesmo_nome_nao_colapsa():
    """Franquia é o caso normal numa busca por categoria.

    Casar só por nome fazia as 12 lojas "Cacau Show" da cidade virarem uma
    linha só — 11 leads desapareciam do histórico.
    """
    _setup()
    db.save_and_decorate("Campinas", "chocolates", "local", [
        _lead("Cacau Show", address="Av. Brasil, 100"),
        _lead("Cacau Show", address="Rua XV, 900"),
    ])
    rows = db.list_leads()
    assert len(rows) == 2
    assert {row["address"] for row in rows} == {"Av. Brasil, 100", "Rua XV, 900"}


def test_lead_sem_endereco_completa_linha_existente():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Sem End", address="")])
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Sem End", address="Rua Nova, 5")])
    rows = db.list_leads()
    assert len(rows) == 1  # completou o cadastro em vez de duplicar
    assert rows[0]["address"] == "Rua Nova, 5"


def test_mesmo_nome_em_cidades_diferentes_sao_leads_distintos():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia Dupla", address="")])
    db.save_and_decorate("Sao Paulo", "barbearias", "local", [_lead("Barbearia Dupla", address="")])
    assert len(db.list_leads()) == 2


def test_busca_escapa_curinga_do_like():
    _setup()
    db.save_and_decorate("Campinas", "barbearias", "local", [_lead("Barbearia ABC")])
    # '%' e '_' são curingas do LIKE: sem escape retornavam o histórico inteiro.
    assert db.list_leads(search="%") == []
    assert db.list_leads(search="_") == []
    assert len(db.list_leads(search="ABC")) == 1