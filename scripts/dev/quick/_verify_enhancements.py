from config import get_connection
from datetime import date
with get_connection() as conn:
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM tareas WHERE fecha_planificada IS NOT NULL')
    plan_count = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM tareas WHERE fecha_vencimiento IS NOT NULL AND fecha_vencimiento < %s AND estado IN ('pendiente','en_progreso','bloqueada')", (date.today(),))
    overdue = cur.fetchone()[0]
    cur.execute('SELECT COUNT(*) FROM tareas_historial')
    hist_total = cur.fetchone()[0]
    print(f'Con fecha_planificada: {plan_count}')
    print(f'Vencidas (no completadas con fecha en pasado): {overdue}')
    print(f'Eventos historial totales: {hist_total}')
    cur.execute("""SELECT t.id,t.titulo,t.estado,t.fecha_vencimiento,t.fecha_planificada
                   FROM tareas t WHERE t.fecha_vencimiento IS NOT NULL AND t.fecha_vencimiento < %s
                   ORDER BY t.id DESC LIMIT 5""", (date.today(),))
    print('\nEjemplos vencidas:')
    for r in cur.fetchall():
        print(' -', r)
    cur.close()
print('Verificación finalizada.')
