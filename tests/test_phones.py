# test_phones.py
from lume.phones import (
    is_mobile,
    normalize_phone,
    whatsapp_from_phone,
    whatsapp_from_url,
    whatsapp_link,
)


def test_normalize_ddd_com_zero():
    assert normalize_phone("019988887777") == "19988887777"


def test_normalize_com_codigo_pais():
    assert normalize_phone("+55 19 98888-7777") == "19988887777"
    assert normalize_phone("+5511988887777") == "11988887777"


def test_normalize_ja_limpo():
    assert normalize_phone("11988887777") == "11988887777"
    assert normalize_phone("1132324444") == "1132324444"


def test_normalize_0800_intacto():
    assert normalize_phone("0800 123 4567") == "08001234567"


def test_normalize_vazio():
    assert normalize_phone("") == ""
    assert normalize_phone(None) == ""


def test_is_mobile_so_celular():
    assert is_mobile("11988887777") is True
    assert is_mobile("+55 11 98888-7777") is True
    assert is_mobile("1132324444") is False  # fixo
    assert is_mobile("0800 123 4567") is False
    assert is_mobile("") is False


def test_whatsapp_from_url_wa_me():
    assert whatsapp_from_url("https://wa.me/5511988887777") == "11988887777"
    assert whatsapp_from_url("wa.me/5511988887777?text=oi") == "11988887777"


def test_whatsapp_from_url_api_com_query():
    assert whatsapp_from_url("https://api.whatsapp.com/send?phone=5511988887777") == "11988887777"
    assert whatsapp_from_url("https://web.whatsapp.com/send?phone=551132324444") == "1132324444"


def test_whatsapp_from_url_sem_numero():
    assert whatsapp_from_url("https://wa.link/abc123") == ""
    assert whatsapp_from_url("https://chat.whatsapp.com/AbCdEf123") == ""
    assert whatsapp_from_url("https://instagram.com/loja") == ""
    assert whatsapp_from_url("") == ""


def test_whatsapp_from_phone_deduz_do_celular():
    assert whatsapp_from_phone("11988887777") == "11988887777"
    assert whatsapp_from_phone("1132324444") == ""  # fixo não presume WhatsApp
    assert whatsapp_from_phone("0800 123 4567") == ""


def test_whatsapp_link():
    assert whatsapp_link("11988887777") == "https://wa.me/5511988887777"
    assert whatsapp_link("1132324444") == "https://wa.me/551132324444"
    assert whatsapp_link("0800 123 4567") == ""
    assert whatsapp_link("") == ""