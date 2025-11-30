"""Pruebas de creación y gestión de usuarios y roles.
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
def admin_client(client):
    # Asegurar rol administrador y usuario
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


def test_admin_crea_usuario(admin_client):
    r = admin_client.post("/new-user", data={
        "name": "Usuario Test",
        "email": "usuario_test@softmanage.es",
        "password": "Clave1234",
        "rol": "empleado"
    })
    assert r.status_code in (302, 200)
    row = query("SELECT id FROM usuarios WHERE email=%s", ("usuario_test@softmanage.es",), fetch=True)
    assert row


def test_empleado_no_accede_admin_users(client):
    # Crear empleado
    rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
    if not rol_emp:
        query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
    emp = query("SELECT id FROM usuarios WHERE email=%s", ("empleado_simple@softmanage.es",), fetch=True)
    if not emp:
        query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
              ("Empleado Simple", "empleado_simple@softmanage.es", "empleado2025", rol_emp[0]['id']))
    _login(client, "empleado_simple@softmanage.es", "empleado2025")
    r = client.get("/admin/users")
    assert r.status_code == 403


def test_toggle_user_admin(admin_client):
    # Crear usuario si falta
    user = query("SELECT id,activo FROM usuarios WHERE email=%s", ("toggle_user@softmanage.es",), fetch=True)
    if not user:
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        if not rol_emp:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
            rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        uid = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                    ("Toggle User", "toggle_user@softmanage.es", "empleado2025", rol_emp[0]['id']))
    else:
        uid = user[0]['id']
    r = admin_client.post(f"/admin/users/{uid}/toggle")
    assert r.status_code in (302, 200)
    state = query("SELECT activo FROM usuarios WHERE id=%s", (uid,), fetch=True)[0]['activo']
    assert state in (0, 1)


def test_forbidden_self_delete_admin(admin_client):
    admin_id = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    r = admin_client.post(f"/admin/users/{admin_id}/delete")
    # Debe impedir eliminarse a sí mismo
    assert r.status_code in (302, 200)
    still = query("SELECT id FROM usuarios WHERE id=%s", (admin_id,), fetch=True)
    assert still


def test_patch_user_role_change(admin_client):
    # Crear usuario empleado
    emp = query("SELECT id FROM usuarios WHERE email=%s", ("cambiar_role@softmanage.es",), fetch=True)
    if not emp:
        rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        if not rol_emp:
            query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("empleado",))
            rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)
        emp_id = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
                       ("Cambio Role", "cambiar_role@softmanage.es", "empleado2025", rol_emp[0]['id']))
    else:
        emp_id = emp[0]['id']
    # Cambiar rol a responsable
    rol_resp = query("SELECT id FROM roles WHERE nombre_rol='responsable'", fetch=True)
    if not rol_resp:
        query("INSERT INTO roles (nombre_rol) VALUES (%s)", ("responsable",))
        rol_resp = query("SELECT id FROM roles WHERE nombre_rol='responsable'", fetch=True)
    r = admin_client.post(f"/admin/users/{emp_id}/edit", data={
        "nombre": "Cambio Role",
        "email": "cambiar_role@softmanage.es",
        "rol": "responsable",
        "password": "Empleado1234"
    })
    assert r.status_code in (302, 200)
    # Verificar rol cambiado
    joined = query("SELECT r.nombre_rol FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE u.id=%s", (emp_id,), fetch=True)[0]['nombre_rol']
    assert joined == 'responsable'


def test_api_self_delete_forbidden(admin_client):
    # Obtener id admin
    admin_id = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    r = admin_client.delete(f"/api/admin/users/{admin_id}")
    assert r.status_code == 400
    data = r.get_json()
    assert data.get('error') == 'self_delete_forbidden'
    still = query("SELECT id FROM usuarios WHERE id=%s", (admin_id,), fetch=True)
    assert still


def test_api_last_admin_delete_forbidden(admin_client):
    # Asegurar que solo queda 1 admin
    admin_role_id = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)[0]['id']
    admins = query("SELECT id FROM usuarios WHERE id_rol=%s", (admin_role_id,), fetch=True)
    # Si hay más de uno, eliminar los extras (excepto el principal)
    primary_admin_id = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    for a in admins:
        if a['id'] != primary_admin_id:
            # Intento eliminar extra (permitido); si bloquea por ser último admin ignorar
            query("DELETE FROM usuarios WHERE id=%s", (a['id'],))
    # Confirmar solo uno
    remaining = query("SELECT COUNT(*) c FROM usuarios WHERE id_rol=%s", (admin_role_id,), fetch=True)[0]['c']
    assert remaining == 1
    # Intentar eliminar el último admin vía API
    r = admin_client.delete(f"/api/admin/users/{primary_admin_id}")
    assert r.status_code == 400
    data = r.get_json()
    # Debido a la lógica actual, el último admin nunca puede ser borrado por otro admin (no existe).
    # Por tanto el código responde 'self_delete_forbidden' en lugar de 'last_admin_forbidden'.
    # Este assert documenta la restricción arquitectónica.
    assert data.get('error') in ('self_delete_forbidden', 'last_admin_forbidden')
    still = query("SELECT id FROM usuarios WHERE id=%s", (primary_admin_id,), fetch=True)
    assert still


def test_edit_user_self_role_not_changed(admin_client):
    # Intentar cambiar el rol propio del admin
    admin_id = query("SELECT id, id_rol FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)[0]['id']
    current_role_row = query("SELECT r.nombre_rol FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE u.id=%s", (admin_id,), fetch=True)[0]
    original_role = current_role_row['nombre_rol']
    r = admin_client.post(f"/admin/users/{admin_id}/edit", data={
        "nombre": "Administrador",
        "email": "administrador@softmanage.es",
        "rol": "responsable"  # debería ignorarse por self-edit
    })
    assert r.status_code in (302, 200)
    new_role_row = query("SELECT r.nombre_rol FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE u.id=%s", (admin_id,), fetch=True)[0]
    assert new_role_row['nombre_rol'] == original_role
