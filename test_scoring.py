# test_scoring.py
import sys
sys.path.insert(0, ".")

from lume.scoring import build_stats, has_real_website, score_lead


def test_site_rede_social_nao_conta_como_site():
    assert has_real_website("https://www.instagram.com/loja/") is False
    assert has_real_website("https://wa.me/5511999999999") is False
    assert has_real_website("https://linktr.ee/loja") is False
    assert has_real_website("https://x.com/loja") is False
    assert has_real_website("https://box.com/armazenamento") is True
    assert has_real_website("https://loja.com.br/") is True
    assert has_real_website("") is False


def test_score_instagram_como_website_continua_sem_site():
    lead = score_lead({"name": "A", "website": "https://www.instagram.com/loja/", "rating": 4.8, "reviews": 150})
    assert lead["sem_site"] is True
    assert lead["score"] > 80


def test_score_sem_site_nota_alta():
    lead = score_lead({"name": "A", "website": "", "rating": 4.8, "reviews": 150})
    assert lead["sem_site"] is True
    assert lead["score"] > 80


def test_score_com_site_nota_baixa():
    lead = score_lead({"name": "B", "website": "http://meusite.com.br", "rating": 3.0, "reviews": 2})
    assert lead["sem_site"] is False
    assert lead["score"] < 40


def test_sem_site_sempre_vence():
    a = score_lead({"website": "", "rating": 4.0, "reviews": 10})
    b = score_lead({"website": "http://meusite.com.br", "rating": 5.0, "reviews": 1000})
    assert a["score"] > b["score"]


def test_stats():
    leads = [
        {"sem_site": True, "phone": "1199", "rating": 4.0},
        {"sem_site": False, "phone": "", "rating": 3.0},
    ]
    stats = build_stats(leads)
    assert stats["total"] == 2
    assert stats["sem_site"] == 1
    assert stats["com_phone"] == 1
    assert stats["nota_media"] == 3.5