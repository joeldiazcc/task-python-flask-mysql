"""Listado y utilidades sobre usuarios.

Uso básico:
  python scripts/maintenance/list_users.py

Opciones:
  --details        Muestra rol y estado
  --reset-admin    Regenera/asegura usuario admin principal (email configurable)
  --email EMAIL    Email admin a resetear/crear (con dominio actual si no lleva @)
  --password PASS  Password para el admin (por defecto foc2025)
"""
from __future__ import annotations
import argparse
from werkzeug.security import generate_password_hash
from config import get_connection

def list_users(details: bool):
    with get_connection() as conn:
        cur = conn.cursor()
        if details:
            cur.execute("""SELECT u.id,u.nombre,u.email,r.nombre_rol,u.activo,u.creado_en
                           FROM usuarios u JOIN roles r ON r.id=u.id_rol ORDER BY u.id""")
            rows = cur.fetchall()
            print(f"Total usuarios: {len(rows)}")
            for r in rows:
                uid, nombre, email, rol, activo, creado = r
                print(f" - {uid:3d} {email:30s} {rol:13s} {'activo' if activo else 'inactivo'} creado:{creado}")
        else:
            cur.execute("SELECT id,email FROM usuarios ORDER BY id")
            for uid, email in cur.fetchall():
                print(f" - {uid:3d} {email}")
        cur.close()

def reset_admin(email: str, password: str):
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM roles WHERE nombre_rol='administrador'")
        role_row = cur.fetchone()
        role_id = role_row[0] if role_row else 1
        cur.execute("SELECT id FROM usuarios WHERE email=%s", (email,))
        row = cur.fetchone()
        pwd_hash = generate_password_hash(password)
        if row:
            cur.execute("UPDATE usuarios SET contrasena=%s, id_rol=%s, activo=1 WHERE id=%s", (pwd_hash, role_id, row[0]))
            print(f"[OK] Admin actualizado: {email}")
        else:
            cur.execute("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)", ("Admin", email, pwd_hash, role_id))
            print(f"[OK] Admin creado: {email}")
        conn.commit()
        cur.close()

def main():  # pragma: no cover
    parser = argparse.ArgumentParser()
    parser.add_argument('--details', action='store_true')
    parser.add_argument('--reset-admin', action='store_true')
    parser.add_argument('--email', default='admin@softmanage.es')
    parser.add_argument('--password', default='foc2025')
    args = parser.parse_args()
    if args.reset_admin:
        if '@' not in args.email:
            args.email = f"{args.email}@softmanage.es"
        reset_admin(args.email.lower(), args.password)
    list_users(args.details)

if __name__ == '__main__':
    main()
