from config import get_connection
from collections import defaultdict

with get_connection() as conn:
    cur = conn.cursor()
    cur.execute("""SELECT p.nombre, t.estado, COUNT(t.id)
                   FROM proyectos p LEFT JOIN tareas t ON t.id_proyecto=p.id
                   GROUP BY p.id,p.nombre,t.estado ORDER BY p.id""")
    rows = cur.fetchall()
    agg = defaultdict(lambda: defaultdict(int))
    for nombre, estado, count in rows:
        agg[nombre][estado or 'sin_estado'] += count
    print('Tareas por proyecto y estado:')
    for proyecto, estados in agg.items():
        total = sum(estados.values())
        detalle = ', '.join(f"{e}:{c}" for e,c in estados.items())
        print(f" - {proyecto} -> {total} ({detalle})")
    cur.close()
