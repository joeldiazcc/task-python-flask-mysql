"""Pruebas de interfaz (endpoints Flask).

Incluyen autenticación y operaciones CRUD básicas vía HTTP. Se asume seed
con usuario administrador; si no existe se crea. Usa cliente de prueba de Flask.
"""
import pytest
from app import app, query, ensure_schema_update


@pytest.fixture(scope="session")
def client(db_ready):
    if not db_ready:
        pytest.skip("DB no disponible")
    ensure_schema_update()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def _login(c, email, password):
    return c.post("/login", data={"email": email, "password": password}, follow_redirects=False)


@pytest.fixture()
def auth_client(client):
    # asegurar admin
    admin = query("SELECT id,contrasena FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
    if not admin:
        rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
        if not rol_admin:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("administrador",))
            rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
        rid = rol_admin[0]["id"]
        query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
              ("Administrador", "administrador@softmanage.es", "admin2025", rid))
    r = _login(client, "administrador@softmanage.es", "admin2025")
    assert r.status_code in (302, 200)
    return client


def test_login_no_autenticado(client):
    r = client.get("/panel")
    # debería redirigir a /login
    assert r.status_code in (302, 401, 403)


def test_crear_tarea_post(auth_client):
    # Usamos endpoint HTML /new-task
    r = auth_client.post("/new-task", data={"title": "UI Task", "description": "Via POST"})
    assert r.status_code in (302, 200)
    row = query("SELECT id FROM tareas WHERE titulo=%s", ("UI Task",), fetch=True)
    assert row


def test_listar_tareas_filtradas(auth_client):
    # Crear dos tareas con diferentes prioridades
    for title, pr in [("Filtrar1", "alta"), ("Filtrar2", "media")]:
        query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente',%s,%s,%s)",
              (title, "", pr, _owner_id(), _proyecto_general()))
    r = auth_client.get("/panel?prioridad=alta")
    txt = r.get_data(as_text=True).lower()
    assert "filtrar1" in txt and "filtrar2" not in txt


def test_ordenar_tareas_titulo(auth_client):
    # Usamos prefijo común + filtro q para garantizar que ambas aparezcan en la página
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
        ("testsort_zzz", "", _owner_id(), _proyecto_general()))
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
        ("testsort_aaa", "", _owner_id(), _proyecto_general()))
    r = auth_client.get("/panel?order=titulo_asc&q=testsort&page_size=50")
    text = r.get_data(as_text=True)
    assert "testsort_aaa" in text and "testsort_zzz" in text
    assert text.find("testsort_aaa") < text.find("testsort_zzz")


def test_estadisticas_globales(auth_client):
    # Usamos endpoint JSON de métricas
    r = auth_client.get("/api/metrics/plan")
    assert r.status_code == 200
    data = r.get_json()
    assert {"on_time", "late_done", "late_open", "total_planificadas"}.issubset(data.keys())


def test_historial_paginado_endpoint(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("Hist EP", "", _owner_id(), _proyecto_general()))
    for i in range(7):
        query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion,autor_id) VALUES (%s,%s,%s,%s)", (tid, 'comentario', f"UI {i}", _owner_id()))
    r = auth_client.get(f"/api/tareas/{tid}/historial?limit=3&offset=3")
    assert r.status_code == 200
    data = r.get_json()
    assert data["count"] == 3


def test_actualizar_tarea_endpoint(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("ActualizarUI", "", _owner_id(), _proyecto_general()))
    r = auth_client.post(f"/update-task/{tid}", data={"estado": "completada"})
    assert r.status_code in (302, 200)
    row = query("SELECT estado FROM tareas WHERE id=%s", (tid,), fetch=True)[0]
    assert row["estado"] == "completada"


def test_borrar_historial_endpoint(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("HistDel", "", _owner_id(), _proyecto_general()))
    query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion,autor_id) VALUES (%s,%s,%s,%s)", (tid, 'comentario', 'Eliminar', _owner_id()))
    hid = query("SELECT id FROM tareas_historial WHERE id_tarea=%s ORDER BY id DESC LIMIT 1", (tid,), fetch=True)[0]["id"]
    # Endpoint API delete
    r = auth_client.delete(f"/api/historial/{hid}")
    assert r.status_code == 200
    left = query("SELECT id FROM tareas_historial WHERE id=%s", (hid,), fetch=True)
    assert left == []


def test_404_recurso_inexistente(auth_client):
    r = auth_client.get("/api/tareas/999999")
    assert r.status_code == 404
    data = r.get_json()
    assert data.get("error")


def test_logout(auth_client):
    # Realiza logout y comprueba que /panel ya no es accesible sin redirección
    r = auth_client.get("/logout")
    assert r.status_code in (302, 200)
    r2 = auth_client.get("/panel")
    # Debe redirigir a login (302) o devolver no autorizado (403)
    assert r2.status_code in (302, 403, 401)


def test_api_get_tarea(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("ApiGet", "X", _owner_id(), _proyecto_general()))
    r = auth_client.get(f"/api/tareas/{tid}")
    assert r.status_code == 200
    data = r.get_json()
    assert data["tarea"]["titulo"] == "ApiGet"


def test_api_patch_tarea_cambio_estado_prioridad_historial(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("PatchHist", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={"estado": "en_progreso", "prioridad": "alta"})
    assert r.status_code == 200
    hist = query("SELECT tipo FROM tareas_historial WHERE id_tarea=%s", (tid,), fetch=True)
    tipos = {h['tipo'] for h in hist}
    # Debe contener al menos uno de los cambios
    assert 'cambio_estado' in tipos or 'cambio_prioridad' in tipos


def test_api_patch_tarea_finalizacion_historial(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("PatchFinal", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={"estado": "completada"})
    assert r.status_code == 200
    hist = query("SELECT tipo FROM tareas_historial WHERE id_tarea=%s", (tid,), fetch=True)
    tipos = {h['tipo'] for h in hist}
    assert 'finalizacion' in tipos


def test_api_patch_tarea_reasignacion_historial(auth_client):
    # Crear segundo usuario empleado si falta
    emp = query("SELECT id FROM usuarios WHERE email=%s", ("empleado_reasig@softmanage.es",), fetch=True)
    if not emp:
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        if not rol_emp:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
            rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        emp_id = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                       ("Empleado R", "empleado_reasig@softmanage.es", "empleado2025", rol_emp[0]['id']))
    else:
        emp_id = emp[0]['id']
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("PatchReasig", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={"asignados": [emp_id]})
    assert r.status_code == 200
    hist = query("SELECT tipo,descripcion FROM tareas_historial WHERE id_tarea=%s", (tid,), fetch=True)
    assert any(h['tipo'] == 'reasignacion' for h in hist)


def test_delete_task_owner(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("DeleteOwn", "X", _owner_id(), _proyecto_general()))
    r = auth_client.post("/delete-task", data={"id": str(tid)})
    assert r.status_code in (302, 200)
    gone = query("SELECT id FROM tareas WHERE id=%s", (tid,), fetch=True)
    assert gone == []


def test_delete_task_forbidden(client):
    # Crear empleado y loguear
    emp = query("SELECT id FROM usuarios WHERE email=%s", ("empleado_forbidden@softmanage.es",), fetch=True)
    if not emp:
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        if not rol_emp:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
            rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        emp_id = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                       ("Empleado F", "empleado_forbidden@softmanage.es", "empleado2025", rol_emp[0]['id']))
    else:
        emp_id = emp[0]['id']
    # Loguear empleado
    _login(client, "empleado_forbidden@softmanage.es", "empleado2025")
    # Crear tarea de admin
    admin_tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                      ("TareaAdmin", "X", _owner_id(), _proyecto_general()))
    r = client.post("/delete-task", data={"id": str(admin_tid)})
    # Debe estar prohibido (403) o no eliminarse
    assert r.status_code in (403, 302, 200)
    still = query("SELECT id FROM tareas WHERE id=%s", (admin_tid,), fetch=True)
    assert still  # sigue existiendo


def test_panel_busqueda_q(auth_client):
    # Insertar varias tareas con patrón común y una distinta
    for t in ["buscar_alpha", "buscar_beta", "otra_gamma"]:
        query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
              (t, "", _owner_id(), _proyecto_general()))
    r = auth_client.get("/panel?q=buscar")
    html = r.get_data(as_text=True)
    assert "buscar_alpha" in html and "buscar_beta" in html
    assert "otra_gamma" not in html


def test_panel_paginacion(auth_client):
    # Crear suficientes tareas para obligar varias páginas (page_size default=12)
    for i in range(15):
        query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
              (f"page_task_{i}", "", _owner_id(), _proyecto_general()))
    r1 = auth_client.get("/panel?page=1")
    r2 = auth_client.get("/panel?page=2")
    h1 = r1.get_data(as_text=True)
    h2 = r2.get_data(as_text=True)
    # Contar tarjetas tarea en cada página usando atributo data-task-id
    import re
    ids_page1 = re.findall(r"data-task-id=\"(\d+)\"", h1)
    ids_page2 = re.findall(r"data-task-id=\"(\d+)\"", h2)
    assert len(ids_page1) > 0
    assert len(ids_page2) > 0
    # No deben ser exactamente iguales (paginación efectiva)
    assert set(ids_page1) != set(ids_page2)


def test_panel_view_all_empleado_readonly(client):
    # Crear empleado y proyectos/tareas de otro usuario (admin)
    emp = query("SELECT id FROM usuarios WHERE email=%s", ("empleado_viewall@softmanage.es",), fetch=True)
    if not emp:
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        if not rol_emp:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
            rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        emp_id = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                       ("Empleado View", "empleado_viewall@softmanage.es", "empleado2025", rol_emp[0]['id']))
    else:
        emp_id = emp[0]['id']
    # Loguear empleado
    _login(client, "empleado_viewall@softmanage.es", "empleado2025")
    # Crear una tarea del admin para que aparezca
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
          ("AdminTaskViewAll", "", _owner_id(), _proyecto_general()))
    r = client.get("/panel?view_all=1")
    html = r.get_data(as_text=True)
    # Verificar que existen tarjetas de tareas y alguna está readonly
    import re
    task_ids = re.findall(r"data-task-id=\"(\d+)\"", html)
    assert task_ids  # hay tareas visibles
    assert ('data-readonly="1"' in html) or ('disabled' in html)


# ---------------------------------------------------------------------------
# Helpers internos (evitan repetir SELECTs)
# ---------------------------------------------------------------------------
def _owner_id():
    row = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
    return row[0]["id"]


def _proyecto_general():
    row = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
    if row:
        return row[0]["id"]
    pid = query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "base"))
    return pid
