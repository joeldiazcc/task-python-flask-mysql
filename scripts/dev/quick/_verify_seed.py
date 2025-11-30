from config import get_connection
with get_connection() as conn:
    cur = conn.cursor()
    cur.execute('SELECT email,id_rol FROM usuarios WHERE email IN (%s,%s,%s,%s)',(
        'joeldiaz@softmanage.es','administrador@softmanage.es','empleado@softmanage.es','responsable@softmanage.es'))
    print('Usuarios sembrados:')
    for row in cur.fetchall():
        print(' -', row)
    cur.execute('SELECT titulo,estado,prioridad,fecha_vencimiento FROM tareas ORDER BY id DESC LIMIT 5')
    print('\nUltimas 5 tareas:')
    for r in cur.fetchall():
        print(' -', r)
    cur.close()
print('\nVerificación completada.')
