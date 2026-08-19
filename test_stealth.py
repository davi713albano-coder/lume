# test_stealth.py
import sys
sys.path.insert(0, ".")

from leadfinder.stealth import STEALTH_SCRIPT, BLOCK_PATTERNS, detect_block


def test_stealth_script_cobre_sinais_criticos():
    assert "navigator.webdriver" in STEALTH_SCRIPT
    assert "window.chrome" in STEALTH_SCRIPT
    assert "loadTimes" in STEALTH_SCRIPT
    assert "csi" in STEALTH_SCRIPT
    assert "permissions.query" in STEALTH_SCRIPT
    assert "plugins" in STEALTH_SCRIPT


def test_detect_block_reconhece_sorry():
    assert detect_block("https://www.google.com/sorry/index") is True


def test_detect_block_reconhece_captcha():
    assert detect_block("https://www.google.com/maps/search/teste", "Digite os caracteres que vê abaixo para continuar") is True


def test_detect_block_feed_ausente_e_bloqueio():
    assert detect_block("https://www.google.com/maps/search/teste", "nossos servidores detectaram tráfego incomum") is True


def test_detect_block_normal_nao_dispara():
    assert detect_block("https://www.google.com/maps/search/pizzarias") is False


def test_block_patterns_existem():
    for pattern in ("sorry", "captcha", "tráfego incomum", "traffic"):
        assert any(p in " ".join(BLOCK_PATTERNS) for p in pattern.split())