"""Pruebas negativas/edge de API PATCH tareas.
"""
import pytest
from app import app, query

@pytest.fixture(scope="session")
def client(db_ready):
    if not db_ready:
        pytest.skip("DB no disponible")
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def _login(c, email, password):
    return c.post("/login", data={"email": email, "password": password}, follow_redirects=False)


@pytest.fixture()
def auth_client(client):
    # Asegurar admin
    rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
    if not rol_admin:
        query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("administrador",))
        rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
    admin = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
    if not admin:
        query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
              ("Administrador", "administrador@softmanage.es", "admin2025", rol_admin[0]['id']))
    _login(client, "administrador@softmanage.es", "admin2025")
    return client


def _proyecto_general():
    row = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
    if row:
        return row[0]['id']
    return query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "base"))


def _owner_id():
    return query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']


def test_api_patch_tarea_invalid_prioridad(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("InvalidPrio", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={"prioridad": "ultra"})  # valor fuera del conjunto
    assert r.status_code == 400
    data = r.get_json()
    assert data.get('error') == 'Sin cambios válidos'


def test_api_patch_tarea_invalid_fecha(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("InvalidFecha", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={"fecha_vencimiento": "2025-13-40"})
    assert r.status_code == 400
    data = r.get_json()
    assert 'Formato de fecha inválido' in data.get('error','')


def test_api_patch_tarea_no_cambios(auth_client):
    tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
                ("NoCambios", "X", _owner_id(), _proyecto_general()))
    r = auth_client.patch(f"/api/tareas/{tid}", json={})
    assert r.status_code == 400
    data = r.get_json()
    assert data.get('error') == 'Sin cambios válidos'
