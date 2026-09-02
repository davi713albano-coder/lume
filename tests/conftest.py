"""Configuração comum dos testes.

Deixa a raiz do projeto importável e aponta o histórico para um banco
temporário — nenhum teste toca o `lume.db` real.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Precisa acontecer antes de qualquer `import lume.db`: o módulo resolve o
# caminho do banco no import.
_TEST_DB = Path(tempfile.gettempdir()) / "lume_test_app.db"
os.environ["LUME_DB"] = str(_TEST_DB)
_TEST_DB.unlink(missing_ok=True)
