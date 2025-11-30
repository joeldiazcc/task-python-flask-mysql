"""Pruebas de exportación CSV de tareas.

Verifica presencia de cabeceras y resumen de estados.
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
    admin = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
    if not admin:
        rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
        if not rol_admin:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("administrador",))
            rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)
        query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
              ("Administrador", "administrador@softmanage.es", "admin2025", rol_admin[0]['id']))
    _login(client, "administrador@softmanage.es", "admin2025")
    return client


def test_export_csv_basico(auth_client):
    # Asegurar al menos una tarea
    proj = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
    if proj:
        pid = proj[0]['id']
    else:
        pid = query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "base"))
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',(SELECT id FROM usuarios WHERE email=%s),%s)",
          ("CSVTask", "Desc", "administrador@softmanage.es", pid))
    r = auth_client.get("/export/csv")
    assert r.status_code == 200
    data = r.data.decode("utf-8-sig")
    assert "titulo,descripcion,estado,prioridad" in data
    assert "CSVTask" in data


def test_export_csv_incluye_resumen_estados(auth_client):
    r = auth_client.get("/export/csv")
    txt = r.data.decode("utf-8-sig")
    # Buscar sección RESUMEN ESTADOS
    assert "RESUMEN ESTADOS" in txt
    # Al menos una línea de estado
    assert "pendiente" in txt or "completada" in txt


def test_export_csv_filtra_prioridad(auth_client):
    # Crear tareas de distintas prioridades
    proj = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)[0]['id']
    uid = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','alta',%s,%s)",
        ("CSVAlta1", "", uid, proj))
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
        ("CSVMedia1", "", uid, proj))
    r = auth_client.get("/export/csv?prioridad=alta")
    data = r.data.decode("utf-8-sig")
    assert "CSVAlta1" in data
    assert "CSVMedia1" not in data


def test_export_csv_filtra_estado_completada(auth_client):
    proj = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)[0]['id']
    uid = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    # Crear una completada y una pendiente
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'completada','media',%s,%s)",
        ("CSVComp1", "", uid, proj))
    query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
        ("CSVPend1", "", uid, proj))
    r = auth_client.get("/export/csv?estado=completada")
    txt = r.data.decode("utf-8-sig")
    assert "CSVComp1" in txt
    assert "CSVPend1" not in txt
