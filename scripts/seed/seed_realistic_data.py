"""Seed de datos realistas.

Uso:
  python scripts/seed/seed_realistic_data.py [--extra-per-project N] [--seed N]
"""
from __future__ import annotations

import sys
from pathlib import Path
# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from datetime import datetime, timedelta, date
import argparse
from random import Random
from typing import Dict, List, Tuple

from werkzeug.security import generate_password_hash

from config import get_connection

RNG = Random(2025)
DATE_START = datetime(2025, 9, 1, 8, 0, 0)
DATE_END = datetime(2025, 12, 1, 18, 0, 0)

ROLES = ["administrador", "responsable", "empleado"]

USERS: List[Tuple[str, str, str, str]] = [
    ("Joel Diaz", "joeldiaz@softmanage.es", "foc2025", "administrador"),
    ("Administrador", "administrador@softmanage.es", "admin2025", "administrador"),
    ("Empleado Demo", "empleado@softmanage.es", "empleado2025", "empleado"),
    ("Responsable Demo", "responsable@softmanage.es", "responsable2025", "responsable"),
]

PROJECTS: List[Tuple[str, str]] = [
    ("Portal Clientes B2B", "web"),
    ("Migración ERP 2025", "erp"),
    ("App Interna Soporte", "mobile"),
    ("Automatización Backups", "infra"),
    ("Dashboard KPIs", "data"),
    ("Integración Pasarela Pago", "backend"),
]

BASE_TASKS = [
    "Análisis de requerimientos",
    "Diseño técnico inicial",
    "Configuración entorno DEV",
    "Implementación módulo core",
    "Integración con sistema externo",
    "Pruebas unitarias",
    "Pruebas de integración",
    "Documentación funcional",
    "Revisión de QA",
    "Despliegue a staging",
]

EXTRA_TASK_PATTERNS = [
    "Optimización consultas",
    "Revisión seguridad",
    "Ajustes UI/UX",
    "Preparar monitoreo",
    "Script migración datos",
    "Backups verificación",
    "Refactor componente",
    "Carga masiva inicial",
    "Reporte métricas",
    "Hardening servidor",
    "Reunión stakeholders",
    "Plan pruebas rendimiento",
]

ESTADOS = ["pendiente", "en_progreso", "bloqueada", "completada"]

STATE_DESCRIPTIONS = {
    "pendiente": "Pendiente de iniciar tras definir alcance detallado.",
    "en_progreso": "Trabajo activo coordinado con el equipo involucrado.",
    "bloqueada": "Bloqueada por dependencia externa o incidencia técnica.",
    "completada": "Finalizada y validada funcionalmente.",
}

STATE_DISTRIBUTION = {"pendiente": 4, "en_progreso": 3, "bloqueada": 1, "completada": 4}

def random_datetime() -> datetime:
    total_seconds = int((DATE_END - DATE_START).total_seconds())
    offset = RNG.randint(0, total_seconds)
    return DATE_START + timedelta(seconds=offset)

def due_date_for(created: datetime) -> date:
    days = RNG.randint(3, 30)
    proposed = created + timedelta(days=days)
    if proposed > DATE_END:
        proposed = DATE_END
    return proposed.date()

def priority_for_state(estado: str) -> str:
    if estado == "bloqueada":
        return RNG.choice(["alta", "critica"])
    if estado == "en_progreso":
        return RNG.choice(["media", "alta"])
    if estado == "pendiente":
        return RNG.choice(["media", "alta"])
    if estado == "completada":
        return RNG.choice(["baja", "media"])
    return "media"

def ensure_roles(cur) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for r in ROLES:
        cur.execute("SELECT id FROM roles WHERE nombre_rol=%s", (r,))
        row = cur.fetchone()
        if row:
            mapping[r] = row[0]
        else:
            cur.execute("INSERT INTO roles (nombre_rol) VALUES (%s)", (r,))
            mapping[r] = cur.lastrowid
    return mapping

def ensure_users(cur, roles: Dict[str, int]) -> Dict[str, int]:
    ids: Dict[str, int] = {}
    for nombre, email, raw_pwd, rol in USERS:
        cur.execute("SELECT id FROM usuarios WHERE email=%s", (email,))
        row = cur.fetchone()
        if row:
            ids[email] = row[0]
            cur.execute(
                "UPDATE usuarios SET id_rol=%s, contrasena=%s, nombre=%s WHERE id=%s",
                (roles.get(rol, roles["empleado"]), generate_password_hash(raw_pwd), nombre, row[0]),
            )
        else:
            cur.execute(
                "INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                (nombre, email, generate_password_hash(raw_pwd), roles.get(rol, roles["empleado"])),
            )
            ids[email] = cur.lastrowid
    return ids

def ensure_projects(cur) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    for nombre, cat in PROJECTS:
        cur.execute("SELECT id FROM proyectos WHERE nombre=%s", (nombre,))
        row = cur.fetchone()
        if row:
            mapping[nombre] = row[0]
        else:
            created = random_datetime()
            cur.execute(
                "INSERT INTO proyectos (nombre,categoria,creado_en) VALUES (%s,%s,%s)",
                (nombre, cat, created),
            )
            mapping[nombre] = cur.lastrowid
    return mapping

def task_exists(cur, title: str) -> bool:
    cur.execute("SELECT id FROM tareas WHERE titulo=%s", (title,))
    return bool(cur.fetchone())

def generate_tasks(cur, user_ids: Dict[str, int], project_ids: Dict[str, int], extra_per_project: int = 0):
    admin_ids = [uid for mail, uid in user_ids.items() if "admin" in mail or "joeldiaz" in mail]
    responsable_ids = [uid for mail, uid in user_ids.items() if "responsable" in mail]
    empleado_ids = [uid for mail, uid in user_ids.items() if "empleado" in mail]
    all_ids = list(user_ids.values())
    for project_name, pid in project_ids.items():
        short = project_name.split()[0]
        estados_list: List[str] = []
        for est, cnt in STATE_DISTRIBUTION.items():
            estados_list.extend([est] * cnt)
        RNG.shuffle(estados_list)
        total_needed = len(BASE_TASKS)
        for idx in range(total_needed):
            estado = estados_list[idx % len(estados_list)]
            base = BASE_TASKS[idx]
            created = random_datetime()
            due = due_date_for(created)
            prioridad = priority_for_state(estado)
            if estado == "bloqueada":
                candidates = responsable_ids or admin_ids or all_ids
            elif estado == "completada":
                candidates = all_ids
            elif estado == "en_progreso":
                candidates = admin_ids + responsable_ids + empleado_ids
            else:
                candidates = empleado_ids + responsable_ids + admin_ids
            assigned = RNG.choice(candidates)
            title = f"{base} - {short}"
            if task_exists(cur, title):
                continue
            descripcion = f"{base} para el proyecto {project_name}. {STATE_DESCRIPTIONS.get(estado,'')}"
            cur.execute(
                """INSERT INTO tareas
                (titulo, descripcion, estado, prioridad, id_usuario, id_proyecto, fecha_vencimiento, creado_en, actualizado_en)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    title,
                    descripcion,
                    estado,
                    prioridad,
                    assigned,
                    pid,
                    due,
                    created,
                    created,
                ),
            )
        if extra_per_project > 0:
            weighted = []
            for est, cnt in STATE_DISTRIBUTION.items():
                weighted.extend([est] * cnt)
            for i in range(extra_per_project):
                estado = RNG.choice(weighted)
                base = EXTRA_TASK_PATTERNS[i % len(EXTRA_TASK_PATTERNS)]
                created = random_datetime()
                due = due_date_for(created)
                prioridad = priority_for_state(estado)
                if estado == "bloqueada":
                    candidates = responsable_ids or admin_ids or all_ids
                elif estado == "completada":
                    candidates = all_ids
                elif estado == "en_progreso":
                    candidates = admin_ids + responsable_ids + empleado_ids
                else:
                    candidates = empleado_ids + responsable_ids + admin_ids
                assigned = RNG.choice(candidates)
                title = f"{base} - {short} - ext{i+1:02d}"
                if task_exists(cur, title):
                    continue
                descripcion = f"{base} para el proyecto {project_name}. {STATE_DESCRIPTIONS.get(estado,'')}"
                cur.execute(
                    """INSERT INTO tareas
                    (titulo, descripcion, estado, prioridad, id_usuario, id_proyecto, fecha_vencimiento, creado_en, actualizado_en)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        title,
                        descripcion,
                        estado,
                        prioridad,
                        assigned,
                        pid,
                        due,
                        created,
                        created,
                    ),
                )

def main():  # pragma: no cover
    parser = argparse.ArgumentParser(description="Seed de datos realistas")
    parser.add_argument("--extra-per-project", type=int, default=0, help="Número de tareas extra a crear por proyecto")
    parser.add_argument("--seed", type=int, default=None, help="Semilla RNG opcional")
    args = parser.parse_args()
    if args.seed is not None:
        global RNG
        RNG = Random(args.seed)
    print("== Seed de datos realistas (septiembre-diciembre 2025) ==")
    if args.extra_per_project:
        print(f"Se generarán {args.extra_per_project} tareas extra por proyecto (si no existen títulos).")
    with get_connection() as conn:
        cur = conn.cursor()
        try:
            roles_map = ensure_roles(cur)
            print(f"Roles asegurados: {roles_map}")
            user_ids = ensure_users(cur, roles_map)
            print(f"Usuarios asegurados: {user_ids}")
            project_ids = ensure_projects(cur)
            print(f"Proyectos asegurados: {project_ids}")
            generate_tasks(cur, user_ids, project_ids, extra_per_project=args.extra_per_project)
            conn.commit()
            cur.execute("SELECT COUNT(*) FROM tareas")
            total_tasks = cur.fetchone()[0]
            print(f"Total de tareas ahora en BD: {total_tasks}")
        finally:
            cur.close()
    print("Listo ✅. Puedes iniciar la app y loguear con los usuarios definidos.")

if __name__ == "__main__":
    main()
