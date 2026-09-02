# test_export.py
import io

from openpyxl import load_workbook

from lume.export import COLUMNS, HISTORY_COLUMNS, build_csv, build_xlsx

LEAD = {
    "score": 87.5,
    "name": "Pizzaria do Zé",
    "sem_site": True,
    "website": "",
    "phone": "11988887777",
    "whatsapp": "11988887777",
    "instagram": "https://www.instagram.com/pizzariadoze/",
    "rating": 4.8,
    "reviews": 210,
    "address": "Av. Paulista, 1000",
    "maps_url": "https://maps/1",
}


def _csv_text(leads, columns=None) -> str:
    return build_csv(leads, columns).decode("utf-8-sig")


def test_csv_traz_todas_as_colunas():
    text = _csv_text([LEAD])
    for _, label in COLUMNS:
        assert label in text


def test_csv_abre_no_excel_com_acento():
    # BOM: sem ele o Excel mostra "Pizzaria do ZÃ©".
    assert build_csv([LEAD]).startswith(b"\xef\xbb\xbf")
    assert "Pizzaria do Zé" in _csv_text([LEAD])


def test_csv_sem_site_vira_sim_ou_nao():
    assert ",Sim," in _csv_text([LEAD])
    assert ",Nao," in _csv_text([{**LEAD, "sem_site": False}])


def test_csv_whatsapp_vira_link_clicavel():
    assert "https://wa.me/5511988887777" in _csv_text([LEAD])


def test_csv_whatsapp_vazio_nao_inventa_link():
    assert "wa.me" not in _csv_text([{**LEAD, "whatsapp": ""}])


def test_csv_historico_traz_status_e_contexto():
    row = {**LEAD, "status": "contatado", "city": "São Paulo", "category": "pizzarias"}
    text = _csv_text([row], HISTORY_COLUMNS)
    assert "Status" in text and "contatado" in text
    assert "São Paulo" in text and "pizzarias" in text


def test_xlsx_gera_planilha_valida():
    sheet = load_workbook(io.BytesIO(build_xlsx([LEAD]))).active
    assert sheet.title == "Leads"
    assert [cell.value for cell in sheet[1]] == [label for _, label in COLUMNS]
    assert sheet["B2"].value == "Pizzaria do Zé"
    assert sheet["F2"].value == "https://wa.me/5511988887777"


def test_xlsx_lista_vazia_so_tem_cabecalho():
    sheet = load_workbook(io.BytesIO(build_xlsx([]))).active
    assert sheet.max_row == 1
