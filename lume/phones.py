"""Normalização de telefones brasileiros (DDD)."""

import re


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