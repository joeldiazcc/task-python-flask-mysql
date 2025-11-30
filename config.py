"""Configuración y utilidades de conexión a MySQL."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

try:
    from dotenv import load_dotenv 
except Exception:
    def load_dotenv(*args: Any, **kwargs: Any) -> None: 
        return None

load_dotenv() 

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError as exc: 
    raise ImportError(
        "No se encontró 'mysql-connector-python'. Instala con: python -m pip install mysql-connector-python"
    ) from exc


DB_CONFIG: Dict[str, Any] = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "joeldiaz"),
    "password": os.getenv("DB_PASSWORD", "foc2025"),
    "database": os.getenv("DB_NAME", "gestion_tareas"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "auth_plugin": os.getenv("DB_AUTH_PLUGIN") or None,
}


def get_connection(**overrides: Any):
    cfg = {k: v for k, v in DB_CONFIG.items() if v is not None}
    cfg.setdefault("use_pure", True)
    cfg.update(overrides)
    return mysql.connector.connect(**cfg)


def test_connection() -> bool:
    try:
        with get_connection() as conn: 
            return conn.is_connected()
    except MySQLError:
        return False


def fetch_all_tareas(limit: Optional[int] = None):
    sql = "SELECT * FROM tareas"
    if limit:
        sql += " LIMIT %s"
    try:
        with get_connection() as conn: 
            cursor = conn.cursor(dictionary=True)
            try:
                if limit:
                    cursor.execute(sql, (limit,))
                else:
                    cursor.execute(sql)
                return cursor.fetchall()
            finally:
                cursor.close()
    except MySQLError as e:
        if "doesn't exist" in str(e).lower():
            return []
        raise


if __name__ == "__main__": 
    print("Probando conexión...")
    if test_connection():
        print("Conectado ✅")
        tareas = fetch_all_tareas(limit=5)
        print(f"Tareas encontradas ({len(tareas)}):")
        for t in tareas:
            print(" -", t.get("titulo", t))
    else:
        print("No se pudo conectar 🚫")