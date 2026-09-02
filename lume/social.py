"""Links sociais: detecção de agregadores e normalização de perfis.

Rede social não conta como site próprio — é justamente o sinal de quem ainda
precisa de um.
"""

import re

SOCIAL_PATTERN = re.compile(
    r"(?:^|[^a-z0-9])(?:instagram\.com|instagr\.am|facebook\.com|fb\.com|wa\.me|"
    r"wa\.link|whatsapp\.com|twitter\.com|x\.com|tiktok\.com|linktr\.ee|"
    r"youtube\.com|youtu\.be|linkedin\.com|beacons\.ai|m\.me|snapchat\.com|"
    r"pinterest\.com)",
    re.IGNORECASE,
)

# Caminhos do Instagram que não são perfil de negócio.
_NOT_A_PROFILE = frozenset({
    "p", "reel", "reels", "tv", "stories", "explore", "share", "accounts",
    "direct", "discover", "oembed", "embeds", "blog", "about", "legal",
})


def is_social_url(url) -> bool:
    """'https://www.instagram.com/loja/' -> True | 'https://loja.com.br/' -> False."""
    return bool(url) and bool(SOCIAL_PATTERN.search(str(url)))


def normalize_instagram(value) -> str:
    """'https://www.instagram.com/pizzariadoze/?igsh=abc' | '@pizzariadoze' -> 'https://www.instagram.com/pizzariadoze/'

    Links de post/reel (não são perfil) retornam ''.
    """
    text = str(value or "").strip()
    if not text:
        return ""
    if text.startswith("@"):
        text = "instagram.com/" + text[1:]
    text = text.lower().replace("mobile.", "").replace("www.", "")
    match = re.search(r"(?:instagram\.com|instagr\.am)/([a-z0-9_.]+)", text)
    if not match:
        return ""
    handle = match.group(1)
    if handle in _NOT_A_PROFILE:
        return ""
    return f"https://www.instagram.com/{handle}/"
