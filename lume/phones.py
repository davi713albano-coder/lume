"""Normalização de telefones brasileiros (DDD) e links de WhatsApp."""

import re
from urllib.parse import parse_qs, urlparse

# Hosts que representam um contato de WhatsApp.
_WHATSAPP_HOSTS = (
    "wa.me",
    "wa.link",
    "whatsapp.com",
    "api.whatsapp.com",
    "web.whatsapp.com",
    "chat.whatsapp.com",
)


def normalize_phone(value) -> str:
    """Limpa o telefone e remove código do país (55) e prefixo 0 do DDD.

    Ex.: '+55 19 98888-7777' -> '19988887777'
         '019988887777'     -> '19988887777'
         '11988887777'      -> '11988887777'
         '0800 123 4567'    -> '08001234567' (0800 fica intacto)
    """
    digits = re.sub(r"\D", "", str(value or ""))
    if not digits:
        return ""
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if (
        digits.startswith("0")
        and not digits.startswith("0800")
        and len(digits) in (11, 12)
    ):
        digits = digits[1:]
    return digits


def is_mobile(value) -> bool:
    """Celular brasileiro: DDD + 9 dígitos começando em 9 — é o que tem WhatsApp.

    Fixo (10 dígitos) e 0800 ficam de fora.
    """
    digits = normalize_phone(value)
    return len(digits) == 11 and digits[2] == "9"


def whatsapp_from_url(url) -> str:
    """Extrai o número de um link de WhatsApp.

    'https://wa.me/5511988887777'                     -> '11988887777'
    'https://api.whatsapp.com/send?phone=551139999999' -> '1139999999'
    Encurtador sem número ('wa.link/abc') ou convite de grupo -> ''.
    """
    text = str(url or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    try:
        parsed = urlparse(text)
    except ValueError:
        return ""
    host = parsed.netloc.lower().split(":")[0]
    if not any(host == h or host.endswith("." + h) for h in _WHATSAPP_HOSTS):
        return ""
    candidate = parse_qs(parsed.query).get("phone", [""])[0] or parsed.path
    digits = re.sub(r"\D", "", candidate)
    if len(digits) < 10:
        return ""
    return normalize_phone(digits)


def whatsapp_from_phone(value) -> str:
    """Deduz o WhatsApp a partir do telefone — só celular conta."""
    return normalize_phone(value) if is_mobile(value) else ""


def whatsapp_link(value) -> str:
    """'11988887777' -> 'https://wa.me/5511988887777' (clicável na planilha)."""
    digits = normalize_phone(value)
    if len(digits) not in (10, 11) or digits.startswith("0"):
        return ""
    return f"https://wa.me/55{digits}"
