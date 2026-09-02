"""Geração de CSV e Excel a partir da lista de leads."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from lume.phones import whatsapp_link

COLUMNS = [
    ("score", "Score"),
    ("name", "Nome"),
    ("sem_site", "Sem site?"),
    ("website", "Website"),
    ("phone", "Telefone"),
    ("whatsapp", "WhatsApp"),
    ("instagram", "Instagram"),
    ("rating", "Nota"),
    ("reviews", "Avaliacoes"),
    ("address", "Endereco"),
    ("maps_url", "Link Maps"),
]

# Exportação do histórico: acrescenta contexto de onde/quando o lead foi visto
# e o status de follow-up.
HISTORY_COLUMNS = [
    ("status", "Status"),
    ("score", "Score"),
    ("name", "Nome"),
    ("sem_site", "Sem site?"),
    ("website", "Website"),
    ("phone", "Telefone"),
    ("whatsapp", "WhatsApp"),
    ("instagram", "Instagram"),
    ("rating", "Nota"),
    ("reviews", "Avaliacoes"),
    ("address", "Endereco"),
    ("city", "Cidade"),
    ("category", "Categoria"),
    ("created_at", "Visto em"),
    ("maps_url", "Link Maps"),
]

_WIDTHS = {
    "score": 8,
    "name": 40,
    "sem_site": 12,
    "website": 40,
    "phone": 20,
    "whatsapp": 20,
    "instagram": 40,
    "rating": 8,
    "reviews": 12,
    "address": 50,
    "maps_url": 50,
    "status": 12,
    "city": 18,
    "category": 20,
    "created_at": 20,
}

# Colunas que não saem cruas na planilha.
_RENDERERS = {
    "sem_site": lambda value: "Sim" if value else "Nao",
    # WhatsApp vira link clicável direto do Excel/Sheets.
    "whatsapp": whatsapp_link,
}


def _row(lead: dict, columns: list) -> list:
    return [
        _RENDERERS[key](lead.get(key)) if key in _RENDERERS else lead.get(key)
        for key, _ in columns
    ]


def build_csv(leads: list[dict], columns: list = None) -> bytes:
    columns = columns or COLUMNS
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in columns])
    for lead in leads:
        writer.writerow(_row(lead, columns))
    return buffer.getvalue().encode("utf-8-sig")


def build_xlsx(leads: list[dict], columns: list = None) -> bytes:
    columns = columns or COLUMNS
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Leads"

    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col, (_, label) in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=col, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row_idx, lead in enumerate(leads, start=2):
        for col_idx, value in enumerate(_row(lead, columns), start=1):
            sheet.cell(row=row_idx, column=col_idx, value=value)

    for idx, (key, _) in enumerate(columns, start=1):
        sheet.column_dimensions[get_column_letter(idx)].width = _WIDTHS.get(key, 16)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
