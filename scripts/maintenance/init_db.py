"""Contenido movido desde others/init_db.py"""
import sys
from pathlib import Path
import os

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from config import get_connection
from werkzeug.security import generate_password_hash

SCHEMA_FILE = Path(__file__).resolve().parent.parent / 'sql' / 'schema.sql'

SEED_SQL = [
    "INSERT IGNORE INTO roles (id, nombre_rol) VALUES (1,'administrador'),(2,'responsable'),(3,'empleado')",
]

def run_script(sql_text: str):
    statements = [s.strip() for s in sql_text.split(';') if s.strip()]
    with get_connection() as conn:
        cur = conn.cursor()
        for stmt in statements:
            cur.execute(stmt)
        conn.commit()
        cur.close()

def main():
    if not SCHEMA_FILE.exists():
        raise SystemExit(f"No se encontró {SCHEMA_FILE}")
    sql_text = SCHEMA_FILE.read_text(encoding='utf-8')
    run_script(sql_text)
    for seed in SEED_SQL:
        run_script(seed + ';')
    email_domain = os.getenv("EMAIL_DOMAIN", "softmanage.es").lstrip('@')
    admin_name = os.getenv("ADMIN_NAME", "joeldiaz")
    admin_email_raw = os.getenv("ADMIN_EMAIL", "joeldiaz")
    if '@' in admin_email_raw:
        local_part = admin_email_raw.split('@', 1)[0]
    else:
        local_part = admin_email_raw
    admin_email = f"{local_part}@{email_domain}".lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "foc2025")
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM usuarios")
        (count,) = cur.fetchone()
        cur.execute("SELECT id FROM roles WHERE nombre_rol=%s", ("administrador",))
        row = cur.fetchone()
        role_id = row[0] if row else 1
        cur.execute("SELECT id FROM usuarios WHERE email=%s", (admin_email,))
        existing = cur.fetchone()
        pwd_hash = generate_password_hash(admin_password)
        if existing:
            cur.execute(
                "UPDATE usuarios SET nombre=%s, contrasena=%s, id_rol=%s, activo=1 WHERE id=%s",
                (admin_name, pwd_hash, role_id, existing[0]),
            )
            print(f"Usuario admin actualizado: {admin_email}")
        elif count == 0:
            cur.execute(
                "INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                (admin_name, admin_email, pwd_hash, role_id),
            )
            print(f"Usuario administrador creado: {admin_email}")
        else:
            cur.execute(
                "INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                (admin_name, admin_email, pwd_hash, role_id),
            )
            print(f"Usuario administrador adicional creado: {admin_email}")
        cur.execute("SELECT id, email FROM usuarios ORDER BY id")
        all_users = cur.fetchall()
        seen = set()
        updates = []
        for uid, email in all_users:
            if email is None:
                continue
            local = email.split('@', 1)[0].lower()
            new_email = f"{local}@{email_domain}"
            if new_email in seen:
                idx = 2
                while f"{local}{idx}@{email_domain}" in seen:
                    idx += 1
                new_email = f"{local}{idx}@{email_domain}"
            seen.add(new_email)
            if new_email != email:
                updates.append((new_email, uid))
        if updates:
            cur.executemany("UPDATE usuarios SET email=%s WHERE id=%s", updates)
            print(f"Correos normalizados al dominio @{email_domain}: {len(updates)} cambios")
        conn.commit()
        cur.close()
    print("Esquema y datos iniciales aplicados.")

if __name__ == "__main__":
    main()
