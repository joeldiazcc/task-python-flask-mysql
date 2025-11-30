from app import app, query
client = app.test_client()
with client.session_transaction() as sess:
    sess['user_id'] = 1; sess['role'] = 'administrador'; sess['name'] = 'Admin'; sess['email'] = 'admin@softmanage.es'
rows = query('SELECT id FROM tareas ORDER BY id DESC LIMIT 1', fetch=True)
task_id = rows[0]['id'] if rows else None
if not task_id:
    print('No hay tareas para probar.')
else:
    r = client.post(f'/api/tareas/{task_id}/historial', json={'comentario':'Comentario de prueba API'})
    print('POST historial status:', r.status_code, r.json)
    g = client.get(f'/api/tareas/{task_id}/historial?limit=5')
    print('GET historial status:', g.status_code)
    if g.is_json:
        print('Historial items:', g.json.get('count'), 'Total:', g.json.get('total'))
