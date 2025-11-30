"""Pruebas de carga simples.

Se limitan los volúmenes para evitar tiempos excesivos en CI. Ajustar MULTIPLIER
si se desea mayor estrés. Se verifican conteos y tiempos aproximados.
"""
import time
import os
import pytest
from app import query, ensure_schema_update

MULTIPLIER = 1  # subir a 5-10 para estrés real
TIME_THRESHOLD = float(os.getenv("SM_LOAD_THRESHOLD", "30"))  # umbral realista por entorno (Windows/MySQL)


@pytest.fixture(scope="module", autouse=True)
def _init_schema(db_ready):
	if not db_ready:
		pytest.skip("DB no disponible")
	ensure_schema_update()


@pytest.fixture()
def admin_user_id(db_ready):
	if not db_ready:
		pytest.skip("DB no disponible")
	admin = query("SELECT id FROM usuarios WHERE email=%s", ("administrador@softmanage.es",), fetch=True)
	if admin:
		return admin[0]["id"]
	# fallback simple (si seed no corrido)
	rol_admin = query("SELECT id FROM roles WHERE nombre_rol='administrador'", fetch=True)[0]["id"]
	uid = query("INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
				("Administrador", "administrador@softmanage.es", "admin2025", rol_admin))
	return uid


@pytest.fixture()
def proyecto_general_id(db_ready):
	if not db_ready:
		pytest.skip("DB no disponible")
	row = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
	if row:
		return row[0]["id"]
	pid = query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "base"))
	return pid


def test_carga_insercion_masiva_tareas(admin_user_id, proyecto_general_id):
	total = 500 * MULTIPLIER
	inicio = time.time()
	for i in range(total):
		query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
			  (f"Carga{i}", "Bulk", admin_user_id, proyecto_general_id))
	dur = time.time() - inicio
	# Umbral más realista (configurable): ambientes locales/Windows con commits por inserción suelen tardar >10s
	assert dur < TIME_THRESHOLD, f"Duración {dur:.2f}s excede umbral {TIME_THRESHOLD}s"
	rows = query("SELECT COUNT(*) c FROM tareas WHERE id_usuario=%s", (admin_user_id,), fetch=True)[0]["c"]
	assert rows >= total


def test_carga_historial_masivo(admin_user_id, proyecto_general_id):
	tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
				("CargaHist", "BulkH", admin_user_id, proyecto_general_id))
	for i in range(300 * MULTIPLIER):
		query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion,autor_id) VALUES (%s,%s,%s,%s)",
			  (tid, "comentario", f"Evento {i}", admin_user_id))
	c = query("SELECT COUNT(*) c FROM tareas_historial WHERE id_tarea=%s", (tid,), fetch=True)[0]["c"]
	assert c >= 300 * MULTIPLIER


def test_carga_conteos_repetidos(admin_user_id):
	for i in range(50 * MULTIPLIER):
		rows = query("SELECT estado, COUNT(*) c FROM tareas GROUP BY estado", fetch=True)
		assert isinstance(rows, list)


def test_carga_paginacion_historial(admin_user_id, proyecto_general_id):
	tid = query("INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
				("PagHist", "PH", admin_user_id, proyecto_general_id))
	for i in range(40 * MULTIPLIER):
		query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion,autor_id) VALUES (%s,%s,%s,%s)", (tid, 'comentario', f"Log {i}", admin_user_id))
	page = query("SELECT id FROM tareas_historial WHERE id_tarea=%s ORDER BY id DESC LIMIT %s OFFSET %s", (tid, 10, 10), fetch=True)
	assert len(page) == 10

