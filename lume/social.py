"""Detecção de links sociais/agregadores — não contam como site próprio."""

import re

SOCIAL_PATTERN = re.compile(
    r"(?:^|[^a-z0-9])(?:instagram\.com|instagr\.am|facebook\.com|fb\.com|wa\.me|"
    r"wa\.link|whatsapp\.com|twitter\.com|x\.com|tiktok\.com|linktr\.ee|"
    r"youtube\.com|youtu\.be|linkedin\.com|beacons\.ai|m\.me|snapchat\.com|"
    r"pinterest\.com)",
    re.IGNORECASE,
)


def is_social_url(url) -> bool:
    """'https://www.instagram.com/loja/' -> True | 'https://loja.com.br/' -> False."""
    return bool(url) and bool(SOCIAL_PATTERN.search(str(url)))