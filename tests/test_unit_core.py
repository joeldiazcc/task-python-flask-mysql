"""Pruebas unitarias sobre operaciones básicas de BD.

Cada test asume que existe conexión MySQL y esquema creado. Si la conexión
no está disponible se marcarán como SKIP (vía fixture 'db_ready').
"""

import pytest
from app import query, get_user_by_email, ensure_schema_update, log_history


@pytest.fixture(scope="module", autouse=True)
def _init_schema(db_ready):  # Ejecuta creación de tablas auxiliares si pytest desactivó ensure_schema_update
	if not db_ready:
		pytest.skip("DB no disponible")
	ensure_schema_update()  # crea tareas_historial si falta


def _asegurar_proyecto_general():
	row = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
	if row:
		return row[0]["id"]
	query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "base"))
	row = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
	return row[0]["id"]


def _asegurar_roles():
	for r in ("administrador", "responsable", "empleado"):
		exists = query("SELECT id FROM roles WHERE nombre_rol=%s", (r,), fetch=True)
		if not exists:
			query("INSERT INTO roles (nombre_rol) VALUES (%s)", (r,))


def _asegurar_admin():
	_asegurar_roles()
	admin = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
	if admin:
		return admin[0]["id"]
	rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)[0]["id"]
	# contraseña en claro para que login la convierta a hash si procede
	uid = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
				("Administrador", "administrador@softmanage.es", "admin2025", rol_admin))
	return uid


@pytest.fixture()
def admin_user_id(db_ready):
	if not db_ready:
		pytest.skip("DB no disponible")
	return _asegurar_admin()


@pytest.fixture()
def proyecto_general_id(db_ready):
	if not db_ready:
		pytest.skip("DB no disponible")
	return _asegurar_proyecto_general()


def test_insertar_tarea_basica(admin_user_id, proyecto_general_id):
	new_id = query(
		"INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
		("Titulo Basico", "Desc", admin_user_id, proyecto_general_id)
	)
	row = query("SELECT titulo,estado,prioridad FROM tareas WHERE id=%s", (new_id,), fetch=True)[0]
	assert row["titulo"] == "Titulo Basico"
	assert row["estado"] == "pendiente"
	assert row["prioridad"] == "media"


def test_insertar_tarea_con_prioridad(admin_user_id, proyecto_general_id):
	new_id = query(
		"INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','alta',%s,%s)",
		("Titulo Prioridad", "DescP", admin_user_id, proyecto_general_id)
	)
	row = query("SELECT prioridad FROM tareas WHERE id=%s", (new_id,), fetch=True)[0]
	assert row["prioridad"] == "alta"


def test_actualizar_tarea_estado(admin_user_id, proyecto_general_id):
	tid = query(
		"INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
		("Para actualizar", "Desc", admin_user_id, proyecto_general_id)
	)
	query("UPDATE tareas SET estado='completada' WHERE id=%s", (tid,))
	row = query("SELECT estado FROM tareas WHERE id=%s", (tid,), fetch=True)[0]
	assert row["estado"] == "completada"


def test_get_user_by_email(admin_user_id):
	u = get_user_by_email("administrador@softmanage.es")
	assert u is not None
	assert u["id"] == admin_user_id


def test_historial_insercion_autor(admin_user_id, proyecto_general_id):
	tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
				("Con historial", "H", admin_user_id, proyecto_general_id))
	log_history(tid, 'creacion', 'Creada tarea', admin_user_id)
	rows = query("SELECT id_tarea,tipo,autor_id FROM tareas_historial WHERE id_tarea=%s", (tid,), fetch=True)
	assert rows
	assert rows[0]["tipo"] == "creacion"
	assert rows[0]["autor_id"] == admin_user_id


def test_historial_paginacion(admin_user_id, proyecto_general_id):
	tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
				("Paginar", "PH", admin_user_id, proyecto_general_id))
	for i in range(8):
		log_history(tid, 'comentario', f"Paso {i}", admin_user_id)
	page = query("SELECT id,tipo,descripcion FROM tareas_historial WHERE id_tarea=%s ORDER BY id DESC LIMIT %s OFFSET %s",
				 (tid, 3, 3), fetch=True)
	assert len(page) == 3
	ids = [r["id"] for r in page]
	assert ids == sorted(ids, reverse=True)


def test_conteos_estados_global(admin_user_id, proyecto_general_id):
	# Creamos dos tareas y actualizamos una
	t1 = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
			   ("Estado1", "D", admin_user_id, proyecto_general_id))
	t2 = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
			   ("Estado2", "D", admin_user_id, proyecto_general_id))
	query("UPDATE tareas SET estado='completada' WHERE id=%s", (t2,))
	rows = query("SELECT estado, COUNT(*) c FROM tareas WHERE id IN (%s,%s) GROUP BY estado", (t1, t2), fetch=True)
	counts = {r["estado"]: r["c"] for r in rows}
	assert counts.get("pendiente", 0) >= 1
	assert counts.get("completada") == 1


def test_conteos_proyectos_usuario(admin_user_id, proyecto_general_id):
	for i in range(3):
		query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
			  (f"Proyecto{i}", "X", admin_user_id, proyecto_general_id))
	rows = query("SELECT p.id,p.nombre,COUNT(t.id) AS total FROM proyectos p LEFT JOIN tareas t ON t.id_proyecto=p.id GROUP BY p.id,p.nombre HAVING p.id=%s", (proyecto_general_id,), fetch=True)
	assert rows
	assert rows[0]["total"] >= 3


def test_borrar_usuario(admin_user_id):
	# Crear usuario temporal
	rol_emp = query("SELECT id FROM roles WHERE nombre_rol='empleado'", fetch=True)[0]["id"]
	temp_id = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
					("Temporal", "temp_delete@softmanage.es", "tmp2025", rol_emp))
	query("DELETE FROM usuarios WHERE id=%s", (temp_id,))
	rows = query("SELECT id FROM usuarios WHERE id=%s", (temp_id,), fetch=True)
	assert rows == []


def test_borrar_historial(admin_user_id, proyecto_general_id):
	tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
				("HistBorrar", "BH", admin_user_id, proyecto_general_id))
	log_history(tid, 'comentario', 'Eliminar', admin_user_id)
	hid = query("SELECT id FROM tareas_historial WHERE id_tarea=%s ORDER BY id DESC LIMIT 1", (tid,), fetch=True)[0]["id"]
	query("DELETE FROM tareas_historial WHERE id=%s", (hid,))
	left = query("SELECT id FROM tareas_historial WHERE id=%s", (hid,), fetch=True)
	assert left == []

