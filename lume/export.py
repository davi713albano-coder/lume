"""Geração de CSV e Excel a partir da lista de leads."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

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


def _row(lead: dict) -> list:
    return [
        lead.get(key) if key != "sem_site" else ("Sim" if lead.get(key) else "Nao")
        for key, _ in COLUMNS
    ]


def build_csv(leads: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in COLUMNS])
    for lead in leads:
        writer.writerow(_row(lead))
    return buffer.getvalue().encode("utf-8-sig")


def build_xlsx(leads: list[dict]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Leads"

    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col, (_, label) in enumerate(COLUMNS, start=1):
        cell = sheet.cell(row=1, column=col, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row_idx, lead in enumerate(leads, start=2):
        for col_idx, value in enumerate(_row(lead), start=1):
            sheet.cell(row=row_idx, column=col_idx, value=value)

    widths = [8, 40, 12, 40, 20, 20, 40, 8, 12, 50, 50]
    for idx, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + idx)].width = width

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()