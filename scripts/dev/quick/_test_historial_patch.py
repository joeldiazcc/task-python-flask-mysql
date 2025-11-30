import json
from app import app, query
with app.test_client() as c:
    c.post('/login', data={'email':'admin@example.com','password':'admin123'})
    tarea = query('SELECT id FROM tareas ORDER BY id LIMIT 1', fetch=True)[0]['id']
    r = c.post(f'/api/tareas/{tarea}/historial', json={'comentario':'Comentario inicial'})
    print('POST comentario status', r.status_code)
    hist = c.get(f'/api/tareas/{tarea}/historial?limit=5').get_json()
    created = None
    for h in hist['historial']:
        if h['tipo']=='comentario' and 'Comentario inicial' in (h.get('descripcion') or ''):
            created = h
            break
    print('Comentario creado id', created and created['id'])
    if created:
        r2 = c.patch(f"/api/historial/{created['id']}", json={'descripcion':'Comentario editado'})
        print('PATCH comentario status', r2.status_code, r2.get_json())
    usuarios = query('SELECT id FROM usuarios WHERE id<>1 LIMIT 2', fetch=True)
    extra_ids = [u['id'] for u in usuarios]
    if extra_ids:
        r3 = c.patch(f'/api/tareas/{tarea}', json={'asignados': extra_ids})
        print('PATCH reasignacion add status', r3.status_code)
        if len(extra_ids)>1:
            r4 = c.patch(f'/api/tareas/{tarea}', json={'asignados': extra_ids[:1]})
            print('PATCH reasignacion remove status', r4.status_code)
    reasig = query("SELECT tipo, descripcion FROM tareas_historial WHERE id_tarea=%s AND tipo='reasignacion' ORDER BY id DESC LIMIT 5", (tarea,), fetch=True)
    print('Ultimas reasignaciones:', reasig)
