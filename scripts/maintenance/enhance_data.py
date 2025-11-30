"""Contenido movido desde others/enhance_data.py"""
from __future__ import annotations
from datetime import datetime, timedelta, date
from random import Random
import argparse
from config import get_connection

RNG = Random(1337)

def ensure_hist_table(cur):
    cur.execute(
        """CREATE TABLE IF NOT EXISTS tareas_historial (
            id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            id_tarea INT UNSIGNED NOT NULL,
            tipo VARCHAR(30) NOT NULL,
            descripcion TEXT NULL,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_th_tarea FOREIGN KEY (id_tarea) REFERENCES tareas(id) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci"""
    )

def assign_planned_dates(cur):
    cur.execute("SELECT id, creado_en, fecha_vencimiento FROM tareas WHERE fecha_planificada IS NULL")
    rows = cur.fetchall()
    updated = 0
    for tid, creado_en, fecha_venc in rows:
        if not isinstance(creado_en, datetime):
            try:
                creado_dt = datetime.fromisoformat(str(creado_en))
            except Exception:
                continue
        else:
            creado_dt = creado_en
        if fecha_venc:
            if isinstance(fecha_venc, datetime):
                venc_dt = fecha_venc
            else:
                try:
                    venc_dt = datetime.fromisoformat(str(fecha_venc))
                except Exception:
                    venc_dt = creado_dt + timedelta(days=14)
            delta_days = max((venc_dt.date() - creado_dt.date()).days - RNG.randint(1,5), 0)
            fecha_plan = creado_dt.date() + timedelta(days=delta_days)
            if fecha_plan > venc_dt.date():
                fecha_plan = venc_dt.date()
        else:
            fecha_plan = creado_dt.date() + timedelta(days=RNG.randint(7,20))
        cur.execute("UPDATE tareas SET fecha_planificada=%s WHERE id=%s", (fecha_plan, tid))
        updated += 1
    return updated

def mark_overdue(cur, ratio: float = 0.15):
    cur.execute("""SELECT id, fecha_vencimiento, fecha_planificada FROM tareas
                   WHERE estado IN ('pendiente','en_progreso','bloqueada')
                     AND fecha_vencimiento IS NOT NULL
                     AND fecha_vencimiento >= %s""", (date.today(),))
    rows = cur.fetchall()
    if not rows:
        return 0
    to_mark = max(1, int(len(rows) * ratio))
    RNG.shuffle(rows)
    changed = 0
    for tid, fecha_venc, fecha_plan in rows[:to_mark]:
        if not fecha_venc:
            continue
        past = date.today() - timedelta(days=RNG.randint(3,10))
        if fecha_plan and fecha_plan > past:
            cur.execute("UPDATE tareas SET fecha_vencimiento=%s, fecha_planificada=%s WHERE id=%s", (past, past, tid))
        else:
            cur.execute("UPDATE tareas SET fecha_vencimiento=%s WHERE id=%s", (past, tid))
        changed += 1
    return changed

def insert_history(cur, limit: int = 120):
    cur.execute("SELECT id FROM tareas ORDER BY id DESC LIMIT %s", (limit,))
    tareas_ids = [r[0] for r in cur.fetchall()]
    inserted = 0
    for tid in tareas_ids:
        cur.execute("SELECT id FROM tareas_historial WHERE id_tarea=%s LIMIT 1", (tid,))
        if cur.fetchone():
            continue
        events = [
            (tid, 'creacion', 'Tarea registrada en el sistema'),
            (tid, 'actualizacion', 'Prioridad revisada por el responsable'),
            (tid, 'comentario', 'Pendiente coordinar con equipo de QA'),
        ]
        for ev in events:
            cur.execute("INSERT INTO tareas_historial (id_tarea, tipo, descripcion) VALUES (%s,%s,%s)", ev)
            inserted += 1
    return inserted

def insert_comments(cur, sample: int = 80):
    cur.execute("SELECT id FROM tareas ORDER BY RAND() LIMIT %s", (sample,))
    targets = [r[0] for r in cur.fetchall()]
    count = 0
    for tid in targets:
        comments = [
            (tid, 'comentario', 'Revisar dependencia externa.'),
            (tid, 'comentario', 'Actualizar documentación antes de cerrar.'),
        ]
        for c in comments:
            cur.execute("SELECT id FROM tareas_historial WHERE id_tarea=%s AND descripcion=%s LIMIT 1", (tid, c[2]))
            if cur.fetchone():
                continue
            cur.execute("INSERT INTO tareas_historial (id_tarea, tipo, descripcion) VALUES (%s,%s,%s)", c)
            count += 1
    return count

def main():  # pragma: no cover
    parser = argparse.ArgumentParser(description="Mejora de datos de tareas")
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--overdue', action='store_true')
    parser.add_argument('--hist', action='store_true')
    parser.add_argument('--comments', action='store_true')
    parser.add_argument('--ratio-overdue', type=float, default=0.15)
    args = parser.parse_args()
    if not any([args.plan, args.overdue, args.hist, args.comments]):
        args.plan = args.overdue = args.hist = args.comments = True
    print('== Mejora de datos ==')
    with get_connection() as conn:
        cur = conn.cursor()
        ensure_hist_table(cur)
        try:
            if args.plan:
                upd = assign_planned_dates(cur)
                print(f"Asignadas fechas_planificadas a {upd} tareas")
            if args.overdue:
                ch = mark_overdue(cur, ratio=args.ratio_overdue)
                print(f"Marcadas {ch} tareas como vencidas")
            if args.hist:
                ih = insert_history(cur)
                print(f"Eventos de historial insertados: {ih}")
            if args.comments:
                cm = insert_comments(cur)
                print(f"Comentarios adicionales insertados: {cm}")
            conn.commit()
        finally:
            cur.close()
    print('Listo ✅')

if __name__ == '__main__':
    main()
