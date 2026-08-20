# test_phones.py
import sys
sys.path.insert(0, ".")

from lume.phones import normalize_phone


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