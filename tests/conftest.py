"""Configuración global de pytest.

Provee fixture `db_ready` que indica si la conexión MySQL funciona. Si no hay
DB disponible se marcan los tests como SKIP para evitar falsos fallos.
"""
import pytest, sys, os

# Aseguramos que el directorio raíz del proyecto esté en sys.path para importar config/app.
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config import DB_CONFIG
try:
    import mysql.connector
except Exception:
    mysql = None


@pytest.fixture(scope="session")
def db_ready():
    """Prueba conexión rápida con timeout reducido para evitar bloqueos en CI."""
    try:
        cfg = {k: v for k, v in DB_CONFIG.items() if v is not None}
        cfg["connection_timeout"] = 2  # segundos
        # Evita uso del conector C nativo que provoca Access Violation intermitente en Python 3.13 sobre Windows.
        cfg.setdefault("use_pure", True)
        conn = mysql.connector.connect(**cfg)
        ok = conn.is_connected()
        conn.close()
        return ok
    except Exception:
        return False
