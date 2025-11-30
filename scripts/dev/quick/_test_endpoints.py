from app import app
client = app.test_client()
with client.session_transaction() as sess:
    sess['user_id']=1; sess['role']='administrador'; sess['name']='Admin'; sess['email']='admin@softmanage.es'
r1 = client.get('/api/metrics/plan')
print('Metrics status:', r1.status_code)
print(r1.json)
r2 = client.get('/api/tareas/1/historial')
print('Historial tarea 1 status:', r2.status_code)
print(r2.json if r2.is_json else 'No JSON')
