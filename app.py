from __future__ import annotations
import csv, io, os, sys, importlib
from datetime import datetime
from functools import wraps
from typing import Any, Dict, Optional, Tuple
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for, make_response
from werkzeug.security import check_password_hash, generate_password_hash
from config import get_connection, test_connection
os.environ.setdefault("MYSQLCONNECTOR_PURE", "1")
app = Flask(
    __name__,
    template_folder="views",
    static_folder="assets",
    static_url_path="/assets",
)

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
PRIVACY_NOTICE_VERSION = os.getenv("PRIVACY_NOTICE_VERSION", "2025-10-08")

@app.context_processor
def inject_globals():
    from datetime import datetime as _dt
    return {
        "app_version": APP_VERSION,
        "current_year": _dt.utcnow().year,
        "privacy_notice_version": PRIVACY_NOTICE_VERSION,
    }

import sys as _sys_alias
if 'app' not in _sys_alias.modules: _sys_alias.modules['app'] = _sys_alias.modules[__name__]
app.secret_key = os.getenv("FLASK_SECRET", "dev-secret-key-change") 

local_calendar_path = os.path.join(os.path.dirname(__file__), 'calendar')
if os.path.isdir(local_calendar_path):
    if 'calendar' in sys.modules: del sys.modules['calendar']
    try: importlib.import_module('calendar')
    except Exception: pass

import calendar as _calendar_mod
def _calendar_diag(prefix: str = "[CALENDAR DIAG]"):
    mod = _calendar_mod
    path = getattr(mod, '__file__', 'builtin')
    has_day_abbr = hasattr(mod, 'day_abbr')
    return {'file': path,'has_day_abbr': has_day_abbr,'module_type': str(type(mod))}
_cal_info = _calendar_diag('[CALENDAR INIT]')

def query(sql: str, params: Optional[tuple] = None, *, fetch: bool = False, many: bool = False):
    with get_connection() as conn:  
        cur = conn.cursor(dictionary=True)
        try:
            if many:
                cur.executemany(sql, params or [])
                last_id = cur.lastrowid
            else:
                cur.execute(sql, params)
                last_id = cur.lastrowid
            if fetch:
                return cur.fetchall()
            conn.commit()
            return last_id
        finally:
            cur.close()
    return []


def log_history(task_id: int, tipo: str, descripcion: str, autor_id: Optional[int] = None):
    if tipo == 'comentario' and descripcion:
        import re
        descripcion = re.sub(r'<[^>]*?>', '', descripcion)
    try:
        if autor_id:
            if tipo == 'reasignacion':
                pass
            query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion,autor_id) VALUES (%s,%s,%s,%s)", (task_id, tipo, descripcion[:500], autor_id))
        else:
            if tipo == 'reasignacion':
                pass
            query("INSERT INTO tareas_historial (id_tarea,tipo,descripcion) VALUES (%s,%s,%s)", (task_id, tipo, descripcion[:500]))
    except Exception:
        pass


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    rows = query("SELECT * FROM usuarios WHERE email=%s", (email,), fetch=True)
    return rows[0] if rows else None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    rows = query("SELECT * FROM usuarios WHERE id=%s", (user_id,), fetch=True)
    return rows[0] if rows else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def ensure_schema_update():
    try:
        query("ALTER TABLE tareas ADD COLUMN fecha_planificada DATE NULL", None)
    except Exception as e:
        if 'Duplicate' not in str(e) and 'exists' not in str(e).lower():
            pass
    try:
        query("""CREATE TABLE IF NOT EXISTS tareas_asignaciones (
                id_tarea INT NOT NULL,
                id_usuario INT NOT NULL,
                PRIMARY KEY(id_tarea, id_usuario),
                CONSTRAINT fk_ta_tarea FOREIGN KEY (id_tarea) REFERENCES tareas(id) ON DELETE CASCADE,
                CONSTRAINT fk_ta_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""", None)
    except Exception:
        pass
    try:
        query("ALTER TABLE tareas_historial ADD COLUMN autor_id INT UNSIGNED NULL AFTER id_tarea", None)
        try:
            query("ALTER TABLE tareas_historial ADD CONSTRAINT fk_th_autor FOREIGN KEY (autor_id) REFERENCES usuarios(id) ON DELETE SET NULL", None)
        except Exception:
            pass
    except Exception as e:
        if 'Duplicate' not in str(e) and 'exists' not in str(e).lower():
            pass
    try:
        query("ALTER TABLE tareas ADD COLUMN fecha_cierre DATETIME NULL", None)
    except Exception as e:
        if 'Duplicate' not in str(e) and 'exists' not in str(e).lower():
            pass
    try:
        query("""CREATE TABLE IF NOT EXISTS tareas_historial (
                id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                id_tarea INT UNSIGNED NOT NULL,
                tipo VARCHAR(30) NOT NULL,
                descripcion TEXT NULL,
                creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_th_tarea FOREIGN KEY (id_tarea) REFERENCES tareas(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci""", None)
    except Exception:
        pass
    try:
        query("CREATE INDEX idx_th_tarea_creado ON tareas_historial (id_tarea, creado_en)", None)
    except Exception:
        pass
    try:
        query("CREATE INDEX idx_th_tipo ON tareas_historial (tipo)", None)
    except Exception:
        pass
    try:
        query("CREATE INDEX idx_tareas_titulo ON tareas (titulo(100))", None)
    except Exception:
        pass

if not (os.getenv('PYTEST_CURRENT_TEST') or os.getenv('SKIP_SCHEMA_INIT')):
    try:
        ensure_schema_update()
    except Exception:
        pass


_components_dir = os.path.join(os.path.dirname(__file__), 'components')
_calmod_pkg_dir = os.path.join(_components_dir, 'calmod')
if os.path.isdir(_calmod_pkg_dir) and _components_dir not in sys.path:
    sys.path.insert(0, _components_dir)

try:
    from calmod import calendar_bp
    import calmod.routes
except ModuleNotFoundError:
    try:
        _spec = importlib.util.spec_from_file_location(
            'calmod', os.path.join(_calmod_pkg_dir, '__init__.py')) if 'importlib' in globals() else None
        if _spec and _spec.loader:
            calmod = importlib.util.module_from_spec(_spec)
            sys.modules['calmod'] = calmod
            _spec.loader.exec_module(calmod)
            calendar_bp = getattr(calmod, 'calendar_bp')
            _routes_spec = importlib.util.spec_from_file_location(
                'calmod.routes', os.path.join(_calmod_pkg_dir, 'routes.py'))
            if _routes_spec and _routes_spec.loader:
                routes_mod = importlib.util.module_from_spec(_routes_spec)
                sys.modules['calmod.routes'] = routes_mod
                _routes_spec.loader.exec_module(routes_mod)
    except Exception:
        pass
try:
    app.register_blueprint(calendar_bp)
except Exception:
    pass


@app.route('/api/debug/raw-tareas')
@login_required
def debug_raw_tareas():
    uid = session['user_id']
    rows = query("SELECT id, titulo, estado, id_usuario, fecha_vencimiento, fecha_planificada, creado_en FROM tareas ORDER BY id DESC LIMIT 50", fetch=True)
    return jsonify({
        'session_user_id': uid,
        'count': len(rows),
        'tareas': rows
    })


@app.route("/", methods=["GET"])
def root():
    if session.get("user_id"):
        return redirect(url_for("panel"))
    return render_template("index.html")


@app.route("/login", methods=["GET"])
def login_form():
    if session.get("user_id"):
        return redirect(url_for("panel"))
    return render_template("index.html")


@app.route("/privacidad", methods=["GET"])
def privacidad():
    return render_template("privacidad.html")


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    corp_domain = os.getenv("EMAIL_DOMAIN")
    if corp_domain and "@" not in email:
        email = f"{email}@{corp_domain.lstrip('@').lower()}"
    
    user = get_user_by_email(email)
    if not user:
        return render_template("index.html", message="Credenciales inválidas")

    stored = user["contrasena"] or ""
    password_ok = False
    try:
        if stored and "$" in stored: 
            password_ok = check_password_hash(stored, password)
        else:
            if stored == password:
                password_ok = True
                new_hash = generate_password_hash(password)
                query("UPDATE usuarios SET contrasena=%s WHERE id=%s", (new_hash, user["id"]))
    except ValueError:
        if stored == password:
            password_ok = True
            new_hash = generate_password_hash(password)
            query("UPDATE usuarios SET contrasena=%s WHERE id=%s", (new_hash, user["id"]))

    if not password_ok:
        return render_template("index.html", message="Credenciales inválidas")
    if not user.get("activo", 1):
        return render_template("index.html", message="Usuario inactivo")
    session["user_id"] = user["id"]

    role_row = query("SELECT nombre_rol FROM roles WHERE id=%s", (user["id_rol"],), fetch=True)
    session["role"] = role_row[0]["nombre_rol"] if role_row else "empleado"
    session["name"] = user["nombre"]
    session["email"] = user["email"]
    session["surnames"] = ""
    return redirect(url_for("panel"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("root"))


@app.route("/new-user", methods=["POST"])
@role_required("administrador", "responsable")
def new_user():
    name = request.form.get("name", "").strip()
    surnames = request.form.get("surnames", "")
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not (name and email and password):
        flash("Datos incompletos", "danger")
        return redirect(url_for("user_form"))
    import re
    email_regex = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
    if not email_regex.match(email):
        flash("Formato de email inválido", "warning")
        return redirect(url_for("user_form"))
    corp_domain = os.getenv('EMAIL_DOMAIN')
    if corp_domain and '@' not in email:
        email = f"{email}@{corp_domain.lstrip('@').lower()}"
    pwd = password.strip()
    if len(pwd) < 8 or not re.search(r"[A-Za-z]", pwd) or not re.search(r"\d", pwd):
        flash("La contraseña debe tener mínimo 8 caracteres con letras y números", "warning")
        return redirect(url_for("user_form"))
    if re.search(r"\s", pwd):
        flash("La contraseña no puede contener espacios", "warning")
        return redirect(url_for("user_form"))
    if get_user_by_email(email):
        flash("Email ya existe", "warning")
        return redirect(url_for("user_form"))
    rol_form = request.form.get("rol") or "empleado"
    if rol_form not in {"administrador", "responsable", "empleado"}:
        rol_form = "empleado"
    rol_row = query("SELECT id FROM roles WHERE nombre_rol=%s", (rol_form,), fetch=True)
    id_rol = rol_row[0]["id"] if rol_row else 3
    hashed = generate_password_hash(password)
    query(
        "INSERT INTO usuarios (nombre,email,contrasena,id_rol) VALUES (%s,%s,%s,%s)",
        (name, email, hashed, id_rol),
    )
    flash(f"Usuario {email} creado con rol {rol_form}", "success")
    return redirect(url_for("admin_users"))


@app.route("/users/new", methods=["GET"])
@role_required("administrador", "responsable")
def user_form():
    return render_template("new_user.html")


@app.route("/panel", methods=["GET"])
@login_required
def panel():
    session_user_id = session["user_id"]
    target_user_param = request.args.get("user")
    view_all_flag = request.args.get("view_all") == "1"
    if target_user_param and target_user_param.isdigit() and session.get("role") in ("administrador", "responsable"):
        user_id = int(target_user_param)
    else:
        user_id = session_user_id
    project = request.args.get("project")
    estado = request.args.get("estado")
    show_completed_flag = request.args.get("show_completed") == "1"
    prioridad_filtro = request.args.get("prioridad")
    page = max(int(request.args.get("page", 1) or 1), 1)
    page_size = min(max(int(request.args.get("page_size", 12) or 12), 1), 200)
    if estado:
        project = None
    q = request.args.get("q", "").strip()
    order = request.args.get("order", "prioridad_desc")
    order_map = {
        "prioridad_desc": "t.prioridad DESC, t.creado_en DESC",
        "prioridad_asc": "t.prioridad ASC, t.creado_en DESC",
        "fecha_desc": "t.creado_en DESC",
        "fecha_asc": "t.creado_en ASC",
        "titulo_asc": "t.titulo ASC",
        "titulo_desc": "t.titulo DESC",
    }
    order_clause = order_map.get(order, "t.prioridad DESC, t.creado_en DESC")
    show_all_users = (
        session.get("role") in ("administrador", "responsable") and target_user_param == "all"
    ) or (view_all_flag)
    if show_all_users:
        base_sql = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE 1=1"]
        params: list[Any] = []
    else:
        base_sql = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE t.id_usuario=%s"]
        params: list[Any] = [user_id]
    if project and project.isdigit():
        base_sql.append("AND t.id_proyecto=%s")
        params.append(project)
    else:
        if estado and estado in {"pendiente", "en_progreso", "bloqueada", "completada"}:
            base_sql.append("AND t.estado=%s")
            params.append(estado)
        else:
            if show_completed_flag:
                base_sql.append("AND t.estado IN ('pendiente','en_progreso','bloqueada','completada')")
            else:
                base_sql.append("AND t.estado IN ('pendiente','en_progreso','bloqueada')")
    if prioridad_filtro and prioridad_filtro in {"baja","media","alta","critica"}:
        base_sql.append("AND t.prioridad=%s")
        params.append(prioridad_filtro)
    if q:
        like = f"%{q}%"
        base_sql.append("AND t.titulo LIKE %s")
        params.append(like)

    total_rows = query("SELECT COUNT(*) c " + " ".join(base_sql), tuple(params), fetch=True)[0]["c"] if True else 0
    all_base_parts = []
    all_params: list[Any] = []
    if show_all_users:
        all_base_parts.append("FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE 1=1")
    else:
        all_base_parts.append("FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE t.id_usuario=%s")
        all_params.append(user_id)
    if project and project.isdigit():
        all_base_parts.append("AND t.id_proyecto=%s")
        all_params.append(project)
    if prioridad_filtro and prioridad_filtro in {"baja","media","alta","critica"}:
        all_base_parts.append("AND t.prioridad=%s")
        all_params.append(prioridad_filtro)
    if q:
        like_all = f"%{q}%"
        all_base_parts.append("AND t.titulo LIKE %s")
        all_params.append(like_all)
    if show_completed_flag:
        all_base_parts.append("AND t.estado IN ('pendiente','en_progreso','bloqueada','completada')")
    else:
        all_base_parts.append("AND t.estado IN ('pendiente','en_progreso','bloqueada')")
    all_total = query("SELECT COUNT(*) c " + " ".join(all_base_parts), tuple(all_params), fetch=True)[0]['c']
    pages = max((total_rows + page_size - 1) // page_size, 1)
    if page > pages:
        page = pages
    offset = (page - 1) * page_size
    order_clause = f"ORDER BY {order_clause}"
    tasks_sql = (
        "SELECT t.*, p.nombre AS proyecto_nombre, u.nombre AS usuario_nombre, u.email AS usuario_email "
        + " ".join(base_sql)
        + f" {order_clause} LIMIT %s OFFSET %s"
    )
    tasks = query(tasks_sql, tuple(params + [page_size, offset]), fetch=True)
    estados = ["pendiente", "en_progreso", "bloqueada", "completada"]
    proyectos = query("SELECT id, nombre FROM proyectos ORDER BY nombre", fetch=True)
    users = []
    try:
        user_filters = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE 1=1"]
        user_params: list[Any] = []
        if project and project.isdigit():
            user_filters.append("AND t.id_proyecto=%s")
            user_params.append(int(project))
        else:
            if estado and estado in {"pendiente", "en_progreso", "bloqueada", "completada"}:
                user_filters.append("AND t.estado=%s")
                user_params.append(estado)
            else:
                if show_completed_flag:
                    user_filters.append("AND t.estado IN ('pendiente','en_progreso','bloqueada','completada')")
                else:
                    user_filters.append("AND t.estado IN ('pendiente','en_progreso','bloqueada')")
        if prioridad_filtro and prioridad_filtro in {"baja","media","alta","critica"}:
            user_filters.append("AND t.prioridad=%s")
            user_params.append(prioridad_filtro)
        if q:
            like = f"%{q}%"
            user_filters.append("AND t.titulo LIKE %s")
            user_params.append(like)
        users = query(
            "SELECT u.id, u.nombre, u.email, COUNT(t.id) total "
            + " ".join(user_filters)
            + " GROUP BY u.id, u.nombre, u.email HAVING total>0 ORDER BY u.nombre",
            tuple(user_params), fetch=True
        )
    except Exception:
        users = []
    count_sql_parts = ["SELECT estado, COUNT(*) c FROM tareas WHERE 1=1"]
    count_params: list[Any] = []
    if not show_all_users:
        count_sql_parts.append("AND id_usuario=%s")
        count_params.append(user_id)
    if show_all_users and target_user_param != "all" and target_user_param and target_user_param.isdigit():
        count_sql_parts.append("AND id_usuario=%s")
        count_params.append(int(target_user_param))
    if project and project.isdigit():
        count_sql_parts.append("AND id_proyecto=%s")
        count_params.append(project)
    if q:
        like = f"%{q}%"
        count_sql_parts.append("AND titulo LIKE %s")
        count_params.append(like)
    raw_counts = query(" ".join(count_sql_parts + ["GROUP BY estado"]), tuple(count_params), fetch=True)
    state_counts = {rc['estado']: rc['c'] for rc in raw_counts}

    if show_all_users:
        proj_counts = query(
            """SELECT p.id, p.nombre, COUNT(t.id) AS total
                FROM proyectos p
                LEFT JOIN tareas t ON t.id_proyecto = p.id
                WHERE LOWER(TRIM(p.nombre)) <> 'general'
                GROUP BY p.id, p.nombre
                ORDER BY p.nombre""",
            fetch=True
        )
    else:
        proj_counts = query(
            """SELECT p.id, p.nombre, COUNT(t.id) AS total
                FROM proyectos p
                LEFT JOIN tareas t ON t.id_proyecto = p.id AND t.id_usuario=%s
                WHERE LOWER(TRIM(p.nombre)) <> 'general'
                GROUP BY p.id, p.nombre
                ORDER BY p.nombre""",
            (user_id,), fetch=True
        )

    employee_readonly_other = False
    if session.get('role') == 'empleado':
        if show_all_users or (target_user_param and target_user_param.isdigit() and int(target_user_param) != session_user_id):
            employee_readonly_other = True

    return render_template(
        "tasks.html",
        tasks=[
            {
                "id": t["id"],
                "title": t["titulo"],
                "description": t.get("descripcion"),
                "date_task": t["creado_en"],
                "status": t["estado"],
                "priority": t["prioridad"],
                "project": t.get("proyecto_nombre"),
                "user_name": t.get("usuario_nombre"),
                "user_email": t.get("usuario_email"),
                "due_date": t.get("fecha_vencimiento"),
                "overdue": (t.get("fecha_vencimiento") and t.get("estado") != "completada" and (t.get("fecha_vencimiento") < datetime.now().date()) ),
                "fecha_planificada": (
                    t.get("fecha_planificada").date() if hasattr(t.get("fecha_planificada"), 'date') else t.get("fecha_planificada")
                ),
                "fecha_cierre": (
                    t.get("fecha_cierre").date() if hasattr(t.get("fecha_cierre"), 'date') else t.get("fecha_cierre")
                ),
            }
            for t in tasks
        ],
        estados=estados,
        estado_actual=estado,
        q=q,
        proyectos=proyectos,
    users=users,
    all_users_enabled= session.get("role") in ("administrador","responsable"),
    target_user_param=target_user_param,
    show_all_users=show_all_users,
    view_all_flag=view_all_flag,
    employee_readonly_other=employee_readonly_other,
        state_counts=state_counts,
        proj_counts=proj_counts,
        project_actual=project if project and project.isdigit() else None,
        page=page,
        pages=pages,
        page_size=page_size,
    total_rows=total_rows,
    all_total=all_total,
        order=order,
        prioridad_actual=prioridad_filtro,
        show_completed_flag=show_completed_flag,
        app_version=APP_VERSION,
        session_user_id=session_user_id,
    )


def _panel_query_tasks(
        *, user_id: int, show_all_users: bool, target_user_param: str | None,
        project: str | None, estado: str | None, show_completed_flag: bool,
        prioridad_filtro: str | None, q: str, order_clause: str,
        page: int, page_size: int, view_all_flag: bool
):
        """Devuelve (tasks, total_rows, pages, offset) replicando la lógica de panel para uso AJAX."""
        if show_all_users:
                base_sql = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE 1=1"]
                params: list[Any] = []
        else:
                base_sql = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE t.id_usuario=%s"]
                params = [user_id]
        if project and project.isdigit():
                base_sql.append("AND t.id_proyecto=%s")
                params.append(project)
        else:
                if estado and estado in {"pendiente", "en_progreso", "bloqueada", "completada"}:
                        base_sql.append("AND t.estado=%s")
                        params.append(estado)
                else:
                        if show_completed_flag:
                                base_sql.append("AND t.estado IN ('pendiente','en_progreso','bloqueada','completada')")
                        else:
                                base_sql.append("AND t.estado IN ('pendiente','en_progreso','bloqueada')")
        if prioridad_filtro and prioridad_filtro in {"baja","media","alta","critica"}:
                base_sql.append("AND t.prioridad=%s")
                params.append(prioridad_filtro)
        if q:
                like = f"%{q}%"
                base_sql.append("AND t.titulo LIKE %s")
                params.append(like)
        total_rows = query("SELECT COUNT(*) c " + " ".join(base_sql), tuple(params), fetch=True)[0]["c"] if True else 0
        pages = max((total_rows + page_size - 1) // page_size, 1)
        if page > pages:
                page = pages
        offset = (page - 1) * page_size
        order_clause = f"ORDER BY {order_clause}"
        tasks_sql = (
                "SELECT t.*, p.nombre AS proyecto_nombre, u.nombre AS usuario_nombre, u.email AS usuario_email "
                + " ".join(base_sql)
                + f" {order_clause} LIMIT %s OFFSET %s"
        )
        tasks = query(tasks_sql, tuple(params + [page_size, offset]), fetch=True)
        mapped = [
                {
                        "id": t["id"],
                        "title": t["titulo"],
                        "description": t.get("descripcion"),
                        "date_task": t["creado_en"],
                        "status": t["estado"],
                        "priority": t["prioridad"],
                        "project": t.get("proyecto_nombre"),
                        "user_name": t.get("usuario_nombre"),
                        "user_email": t.get("usuario_email"),
                        "due_date": t.get("fecha_vencimiento"),
                        "overdue": (t.get("fecha_vencimiento") and t.get("estado") != "completada" and (t.get("fecha_vencimiento") < datetime.now().date()) ),
                        "fecha_planificada": t.get("fecha_planificada"),
                        "fecha_cierre": t.get("fecha_cierre"),
                }
                for t in tasks
        ]
        return mapped, total_rows, pages, offset


@app.route('/api/panel/task-cards', methods=['GET'])
@login_required
def api_panel_task_cards():
        session_user_id = session['user_id']
        target_user_param = request.args.get('user')
        view_all_flag = request.args.get('view_all') == '1'
        show_all_users = (
                session.get("role") in ("administrador", "responsable") and target_user_param == "all"
        ) or (view_all_flag)
        if show_all_users:
                user_id = session_user_id
        else:
                user_id = session_user_id
        project = request.args.get('project')
        estado = request.args.get('estado')
        show_completed_flag = request.args.get('show_completed') == '1'
        prioridad_filtro = request.args.get('prioridad')
        q = request.args.get('q','').strip()
        order = request.args.get('order', 'prioridad_desc')
        order_map = {
                "prioridad_desc": "t.prioridad DESC, t.creado_en DESC",
                "prioridad_asc": "t.prioridad ASC, t.creado_en DESC",
                "fecha_desc": "t.creado_en DESC",
                "fecha_asc": "t.creado_en ASC",
                "titulo_asc": "t.titulo ASC",
                "titulo_desc": "t.titulo DESC",
        }
        order_clause = order_map.get(order, "t.prioridad DESC, t.creado_en DESC")
        page = max(int(request.args.get('page', 1) or 1), 1)
        page_size = min(max(int(request.args.get('page_size', 12) or 12), 1), 200)
        tasks, total_rows, pages, offset = _panel_query_tasks(
                user_id=user_id,
                show_all_users=show_all_users,
                target_user_param=target_user_param,
                project=project,
                estado=estado,
                show_completed_flag=show_completed_flag,
                prioridad_filtro=prioridad_filtro,
                q=q,
                order_clause=order_clause,
                page=page,
                page_size=page_size,
                view_all_flag=view_all_flag,
        )
        
        proyectos = query("SELECT id, nombre FROM proyectos ORDER BY nombre", fetch=True)
        users = []
        role = (session.get('role') or '').lower()
        if role in ("administrador", "responsable"):
             users = query("SELECT id, nombre FROM usuarios WHERE activo=1 ORDER BY nombre", fetch=True)

        html_parts = []
        estados = ["pendiente", "en_progreso", "bloqueada", "completada"]
        session_email = session.get('email')

        users_opts = "".join([f"<option value='{u['id']}'>{u['nombre']}</option>" for u in users])
        projects_opts = "".join([f"<option value='{p['id']}'>{p['nombre']}</option>" for p in proyectos])

        for task in tasks:
                employee_restrict = (view_all_flag and role=='empleado' and task['user_email'] != session_email)
                
                users_html = ""
                if users:
                     users_html = f"<div class='col-6'><select name='user_id' class='form-select form-select-sm' title='Asignar usuario' {'disabled' if employee_restrict else ''}><option value=''>Usuario…</option>{users_opts}</select></div>"
                
                projects_html = ""
                if proyectos:
                     projects_html = f"<div class='col-6'><select name='project_id' class='form-select form-select-sm' title='Mover a proyecto' {'disabled' if employee_restrict else ''}><option value=''>Proyecto…</option>{projects_opts}</select></div>"

                html_parts.append(f"""
                <div class='col-12 col-sm-6 col-lg-4 col-xxl-3'>
                    <div class='task-card h-100' data-task-status='{task['status']}' data-task-id='{task['id']}' data-owner-email='{task['user_email']}' data-debug-role='{role}' data-debug-users='{len(users)}'>
                        <header class='mb-1 d-flex justify-content-between align-items-start'>
                            <span class='me-2 editable-title' title='Doble click para editar título'>{task['title']} <span class='edit-indicator text-muted'>✎</span></span>
                            <span class='badge bg-secondary-subtle text-dark border small text-uppercase'>{task['priority']}</span>
                        </header>
                        <div class='small text-muted mb-2 editable-desc' title='Doble click para editar descripción' style='min-height:2.2em;'>{(task['description'] or '—')} <span class='edit-indicator text-muted'>✎</span></div>
                        <div class='small mb-2'>
                             {f"<span class='badge bg-primary-subtle text-dark border me-1'>{task['project']}</span>" if task.get('project') else ''}
                             {f"<span class='badge bg-info-subtle text-dark border'>{task['user_name']}</span>" if task.get('user_name') else ''}
                        </div>
                        <div class='d-flex align-items-center gap-2 mb-2'>
                            <span class='badge rounded-pill bg-light text-dark border' data-status='{task['status']}'>{task['status'].replace('_',' ')}</span>
                        </div>
                        <form class='small mb-3' action='/update-task/{task['id']}' method='post' {'data-readonly="1" onsubmit="return false;"' if employee_restrict else ''}>
                            <div class='row g-2 align-items-center'>
                                <div class='col-6'>
                                    <select name='estado' class='form-select form-select-sm' {'disabled' if employee_restrict else ''}>
                                        <option value=''>Estado…</option>
                                        {''.join([f"<option value='{e}'>{e.replace('_',' ')}</option>" for e in estados])}
                                    </select>
                                </div>
                                <div class='col-6'>
                                    <select name='prioridad' class='form-select form-select-sm' {'disabled' if employee_restrict else ''}>
                                        <option value=''>Prioridad…</option>
                                        <option value='baja'>baja</option><option value='media'>media</option><option value='alta'>alta</option><option value='critica'>crítica</option>
                                    </select>
                                </div>
                                {users_html}
                                {projects_html}
                                <div class='col-12 d-flex justify-content-end'>
                                    <button class='btn btn-sm btn-outline-primary' {'disabled' if employee_restrict else ''}>Actualizar</button>
                                </div>
                            </div>
                        </form>
                        <footer class='d-flex justify-content-between align-items-center small text-muted mt-auto'>
                            <time>{task['date_task']}</time>
                            <div class='btn-group btn-group-sm'>
                                <button type='button' class='btn btn-outline-secondary btn-sm' data-hist-btn data-task-id='{task['id']}'>Hist</button>
                                <form action='/delete-task' method='POST' class='m-0' {'style="display:none;"' if employee_restrict else ''} onsubmit="return confirm('¿Eliminar tarea?');">
                                    <input type='hidden' value='{task['id']}' name='id'>
                                    <button type='submit' class='btn btn-outline-danger btn-sm'>Eliminar</button>
                                </form>
                            </div>
                        </footer>
                    </div>
                </div>
                """)
        return make_response({'html': ''.join(html_parts), 'total': total_rows, 'pages': pages})


@app.route("/new-task", methods=["POST"])
@login_required
def new_task():
    title = request.form.get("title", "").strip()
    description = request.form.get("description")
    project_id = request.form.get("project_id")
    assigned_user_id = request.form.get("user_id")
    if not title:
        flash("Título requerido", "danger")
        return redirect(url_for("panel"))
    if project_id and project_id.isdigit():
        proyecto_row = query("SELECT id FROM proyectos WHERE id=%s", (project_id,), fetch=True)
        if proyecto_row:
            id_proyecto = proyecto_row[0]["id"]
        else:
            flash("Proyecto inválido", "warning")
            return redirect(url_for("panel"))
    else:
        proyecto_row = query("SELECT id FROM proyectos WHERE nombre=%s", ("General",), fetch=True)
        if not proyecto_row:
            query("INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)", ("General", "general"))
            proyecto_row = query("SELECT id FROM proyectos WHERE nombre=%s", ("General",), fetch=True)
        id_proyecto = proyecto_row[0]["id"]
    if session.get("role") in ("administrador", "responsable") and assigned_user_id and assigned_user_id.isdigit():
        user_row = query("SELECT id FROM usuarios WHERE id=%s AND activo=1", (assigned_user_id,), fetch=True)
        if user_row:
            id_usuario = user_row[0]["id"]
        else:
            flash("Usuario asignado inválido", "warning")
            return redirect(url_for("panel"))
    else:
        id_usuario = session["user_id"]
    query(
        "INSERT INTO tareas (titulo,descripcion,estado,prioridad,id_usuario,id_proyecto) VALUES (%s,%s,'pendiente','media',%s,%s)",
        (title, description, id_usuario, id_proyecto),
    )
    flash("Tarea creada", "success")
    return redirect(url_for("panel"))


@app.route("/delete-task", methods=["POST"])
@login_required
def delete_task():
    task_id = request.form.get("id")
    if not task_id:
        abort(400)
    t = query("SELECT id_usuario FROM tareas WHERE id=%s", (task_id,), fetch=True)
    if not t:
        abort(404)
    owner_id = t[0]["id_usuario"]
    role = session.get("role")
    if owner_id != session["user_id"] and role not in ("administrador", "responsable"):
        abort(403)
    query("DELETE FROM tareas WHERE id=%s", (task_id,))
    flash("Tarea eliminada", "info")
    return redirect(url_for("panel"))


@app.route("/update-task/<int:task_id>", methods=["POST"])
@login_required
def update_task(task_id: int):
    new_status = request.form.get("estado")
    new_priority = request.form.get("prioridad")
    new_project = request.form.get("project_id")
    new_user = request.form.get("user_id")
    allowed_status = {"pendiente", "en_progreso", "completada", "bloqueada"}
    allowed_priority = {"baja", "media", "alta", "critica"}
    if new_status and new_status not in allowed_status:
        abort(400)
    if new_priority and new_priority not in allowed_priority:
        abort(400)
    t = query("SELECT id_usuario, estado, prioridad, id_proyecto FROM tareas WHERE id=%s", (task_id,), fetch=True)
    if not t:
        abort(404)
    owner_id = t[0]["id_usuario"]
    role = session.get("role")
    if owner_id != session["user_id"] and role not in ("responsable", "administrador"):
        abort(403)
    sets = []
    params: list[Any] = []
    if new_status:
        sets.append("estado=%s")
        params.append(new_status)
    if new_priority:
        sets.append("prioridad=%s")
        params.append(new_priority)
    if session.get("role") in ("administrador", "responsable"):
        if new_project and new_project.isdigit():
            pr = query("SELECT id FROM proyectos WHERE id=%s", (new_project,), fetch=True)
            if pr:
                sets.append("id_proyecto=%s")
                params.append(pr[0]["id"])
        if new_user and new_user.isdigit():
            ur = query("SELECT id FROM usuarios WHERE id=%s AND activo=1", (new_user,), fetch=True)
            if ur:
                sets.append("id_usuario=%s")
                params.append(ur[0]["id"])
    status_was_completed = False
    old_estado = t[0]['estado']
    old_prioridad = t[0]['prioridad']
    old_proyecto = t[0]['id_proyecto']
    if new_status == 'completada':
        status_was_completed = True
    if sets:
        params.append(task_id)
        if status_was_completed:
            sets.append('fecha_cierre=NOW()')
        query(f"UPDATE tareas SET {', '.join(sets)} WHERE id=%s", tuple(params))
        uid = session.get('user_id')
        if new_status and new_status != old_estado and not status_was_completed:
            log_history(task_id, 'cambio_estado', f"Estado: {old_estado} -> {new_status}", uid)
        if new_priority and new_priority != old_prioridad:
            log_history(task_id, 'cambio_prioridad', f"Prioridad: {old_prioridad} -> {new_priority}", uid)
        if new_project and new_project.isdigit() and int(new_project) != old_proyecto:
            log_history(task_id, 'cambio_proyecto', f"Proyecto cambiado (id {old_proyecto} -> {new_project})", uid)
        if status_was_completed:
            log_history(task_id, 'finalizacion', 'Tarea marcada como completada', uid)
    flash("Tarea actualizada", "success")
    return redirect(url_for("panel"))


@app.route('/new-project', methods=['POST'])
@role_required('administrador', 'responsable')
def new_project():
    nombre = request.form.get('nombre', '').strip()
    categoria = request.form.get('categoria', '').strip() or None
    if not nombre:
        flash('Nombre de proyecto requerido', 'danger')
        return redirect(url_for('panel'))
    existing = query('SELECT id FROM proyectos WHERE nombre=%s', (nombre,), fetch=True)
    if existing:
        flash('El proyecto ya existe', 'warning')
        return redirect(url_for('panel'))
    query('INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)', (nombre, categoria))
    flash('Proyecto creado', 'success')
    return redirect(url_for('panel'))


@app.route('/admin/projects', methods=['GET'])
@role_required('administrador', 'responsable')
def admin_projects():
    sort = request.args.get('sort')
    order_clause = 'p.nombre'
    if sort == 'tasks':
        order_clause = 'total_tareas DESC, p.nombre'
    rows = query(
        f"""SELECT p.id, p.nombre, p.categoria, p.creado_en, COUNT(t.id) AS total_tareas
            FROM proyectos p
            LEFT JOIN tareas t ON t.id_proyecto = p.id
            GROUP BY p.id, p.nombre, p.categoria, p.creado_en
            ORDER BY {order_clause}""",
        fetch=True
    )
    return render_template('projects.html', projects=rows, current_sort=sort)


@app.route('/admin/projects/<int:project_id>/edit', methods=['POST'])
@role_required('administrador', 'responsable')
def edit_project(project_id: int):
    nombre = request.form.get('nombre', '').strip()
    categoria = request.form.get('categoria', '').strip() or None
    if not nombre:
        flash('Nombre requerido', 'danger')
        return redirect(url_for('admin_projects'))
    rows = query('SELECT nombre FROM proyectos WHERE id=%s', (project_id,), fetch=True)
    if not rows:
        abort(404)
    original = rows[0]['nombre']
    if original.lower() == 'general' and nombre.lower() != 'general':
        flash('El proyecto base "General" no puede ser renombrado.', 'warning')
        return redirect(url_for('admin_projects'))
    dup = query('SELECT id FROM proyectos WHERE LOWER(nombre)=LOWER(%s) AND id<>%s', (nombre, project_id), fetch=True)
    if dup:
        flash('Ya existe otro proyecto con ese nombre', 'warning')
        return redirect(url_for('admin_projects'))
    query('UPDATE proyectos SET nombre=%s, categoria=%s WHERE id=%s', (nombre, categoria, project_id))
    flash('Proyecto actualizado', 'success')
    return redirect(url_for('admin_projects'))


@app.route('/admin/projects/<int:project_id>/delete', methods=['POST'])
@role_required('administrador', 'responsable')
def delete_project(project_id: int):
    row = query('SELECT nombre FROM proyectos WHERE id=%s', (project_id,), fetch=True)
    if not row:
        abort(404)
    nombre = row[0]['nombre']
    if nombre.lower() == 'general':
        flash('El proyecto base "General" no puede eliminarse.', 'warning')
        return redirect(url_for('admin_projects'))
    count = query('SELECT COUNT(*) AS c FROM tareas WHERE id_proyecto=%s', (project_id,), fetch=True)
    if count and count[0]['c'] > 0:
        flash('No se puede eliminar: tiene tareas asociadas', 'danger')
        return redirect(url_for('admin_projects'))
    query('DELETE FROM proyectos WHERE id=%s', (project_id,))
    flash('Proyecto eliminado', 'info')
    return redirect(url_for('admin_projects'))


@app.route('/admin/projects/<int:project_id>/delete-reassign', methods=['POST'])
@role_required('administrador', 'responsable')
def delete_project_reassign(project_id: int):
    row = query('SELECT nombre FROM proyectos WHERE id=%s', (project_id,), fetch=True)
    if not row:
        abort(404)
    nombre = row[0]['nombre']
    if nombre.lower() == 'general':
        flash('No se puede eliminar el proyecto General.', 'warning')
        return redirect(url_for('admin_projects'))
    general = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
    if not general:
        query('INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)', ('General','base'))
        general = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
    general_id = general[0]['id']
    query('UPDATE tareas SET id_proyecto=%s WHERE id_proyecto=%s', (general_id, project_id))
    query('DELETE FROM proyectos WHERE id=%s', (project_id,))
    flash(f'Proyecto "{nombre}" eliminado. Tareas reasignadas a General.', 'info')
    return redirect(url_for('admin_projects'))


@app.route('/api/health', methods=['GET'])
def api_health():
    return {"db_connected": test_connection()}


@app.route('/api/tareas', methods=['GET'])
@login_required
def api_listar_tareas():
    user_id = session['user_id']
    estado = request.args.get('estado')
    project = request.args.get('project')
    q = request.args.get('q','').strip()
    prioridad = request.args.get('prioridad')
    parts = ["FROM tareas t WHERE t.id_usuario=%s"]
    params: list[Any] = [user_id]
    if estado and estado in {"pendiente", "en_progreso", "bloqueada", "completada"}:
        parts.append("AND t.estado=%s")
        params.append(estado)
    if project and project.isdigit():
        parts.append("AND t.id_proyecto=%s")
        params.append(project)
    if q:
        like = f"%{q}%"
        parts.append("AND t.titulo LIKE %s")
        params.append(like)
    if prioridad and prioridad in {"baja","media","alta","critica"}:
        parts.append("AND t.prioridad=%s")
        params.append(prioridad)
    sql = "SELECT t.* " + " ".join(parts) + " ORDER BY t.prioridad DESC, t.creado_en DESC"
    tareas = query(sql, tuple(params), fetch=True)
    return jsonify(tareas)

@app.route('/api/usuarios', methods=['GET'])
@login_required
def api_listar_usuarios():
    rows = query("SELECT id, nombre, email FROM usuarios WHERE activo=1 ORDER BY nombre", fetch=True)
    return jsonify(rows)

@app.route('/api/tareas/<int:task_id>', methods=['GET'])
@login_required
def api_get_tarea(task_id: int):
    tarea_rows = query("SELECT * FROM tareas WHERE id=%s", (task_id,), fetch=True)
    if not tarea_rows:
        return jsonify({'error':'No existe'}), 404
    asignados = query("SELECT id_usuario FROM tareas_asignaciones WHERE id_tarea=%s", (task_id,), fetch=True)
    return jsonify({'tarea': tarea_rows[0], 'asignados': [a['id_usuario'] for a in asignados]})

@app.route('/api/tareas/<int:task_id>/historial', methods=['GET'])
@login_required
def api_tarea_historial(task_id: int):
    limit = min(max(request.args.get('limit', type=int) or 50, 1), 200)
    offset = max(request.args.get('offset', type=int) or 0, 0)
    tipo = request.args.get('tipo')
    allowed_tipos = {None,'comentario','creacion','actualizacion','finalizacion','cambio_estado','cambio_prioridad','reasignacion','cambio_proyecto'}
    if tipo not in allowed_tipos:
        return jsonify({'error':'Tipo inválido'}), 400
    tarea_rows = query('SELECT id FROM tareas WHERE id=%s', (task_id,), fetch=True)
    if not tarea_rows:
        return jsonify({'error': 'No existe'}), 404
    where_extra = ''
    params = [task_id]
    if tipo:
        where_extra = ' AND tipo=%s'
        params.append(tipo)
    total_row = query('SELECT COUNT(*) c FROM tareas_historial WHERE id_tarea=%s'+where_extra, tuple(params), fetch=True)[0]
    rows = query('''SELECT h.id, h.tipo, h.descripcion, h.creado_en, h.autor_id, u.nombre AS autor_nombre
                    FROM tareas_historial h LEFT JOIN usuarios u ON u.id=h.autor_id
                    WHERE h.id_tarea=%s''' + where_extra + ''' ORDER BY h.creado_en DESC, h.id DESC LIMIT %s OFFSET %s''', tuple(params+[limit, offset]), fetch=True)
    return jsonify({'tarea_id': task_id, 'count': len(rows), 'total': total_row['c'], 'limit': limit, 'offset': offset, 'historial': rows})

@app.route('/api/tareas/<int:task_id>/historial', methods=['POST'])
@login_required
def api_tarea_historial_post(task_id: int):
    data = request.get_json(silent=True) or {}
    comentario = (data.get('comentario') or '').strip()
    if not comentario:
        return jsonify({'error':'Comentario requerido'}), 400
    tarea_rows = query('SELECT id FROM tareas WHERE id=%s', (task_id,), fetch=True)
    if not tarea_rows:
        return jsonify({'error':'No existe'}), 404
    uid = session.get('user_id')
    log_history(task_id, 'comentario', comentario[:500], uid)
    return jsonify({'created': True})

@app.route('/api/historial/<int:hist_id>', methods=['DELETE'])
@login_required
def api_delete_historial(hist_id: int):
    rows = query('SELECT id_tarea, tipo, autor_id FROM tareas_historial WHERE id=%s', (hist_id,), fetch=True)
    if not rows:
        return jsonify({'error':'No existe'}), 404
    tipo = rows[0]['tipo']
    autor_id = rows[0]['autor_id']
    # Solo admin/responsable; autor puede borrar sus propios comentarios (solo tipo comentario)
    role = session.get('role')
    uid = session.get('user_id')
    if role not in ('administrador','responsable'):
        if not (tipo=='comentario' and autor_id == uid):
            return jsonify({'error':'Forbidden'}), 403
    try:
        query('DELETE FROM tareas_historial WHERE id=%s', (hist_id,))
    except Exception:
        return jsonify({'error':'No se pudo eliminar'}), 500
    return jsonify({'deleted': True, 'id': hist_id})

@app.route('/api/historial/<int:hist_id>', methods=['PATCH'])
@login_required
def api_editar_historial(hist_id: int):
    data = request.get_json(silent=True) or {}
    nuevo = (data.get('descripcion') or '').strip()
    if not nuevo:
        return jsonify({'error':'Descripción requerida'}), 400
    row = query('SELECT id_tarea, tipo, autor_id FROM tareas_historial WHERE id=%s', (hist_id,), fetch=True)
    if not row:
        return jsonify({'error':'No existe'}), 404
    if row[0]['tipo'] != 'comentario':
        return jsonify({'error':'Sólo comentarios editables'}), 400
    uid = session.get('user_id')
    role = session.get('role')
    if row[0]['autor_id'] != uid and role not in ('administrador','responsable'):
        return jsonify({'error':'Forbidden'}), 403
    # Sanitizar removiendo etiquetas HTML básicas y truncar
    import re
    nuevo = re.sub(r'<[^>]*>', '', nuevo)[:500]
    try:
        query('UPDATE tareas_historial SET descripcion=%s WHERE id=%s', (nuevo, hist_id))
    except Exception:
        return jsonify({'error':'No se pudo actualizar'}), 500
    return jsonify({'updated': True, 'id': hist_id, 'descripcion': nuevo})

@app.route('/api/historial/<int:hist_id>', methods=['GET'])
@login_required
def api_get_historial(hist_id: int):
    row = query('''SELECT h.id, h.id_tarea, h.tipo, h.descripcion, h.creado_en, h.autor_id, u.nombre AS autor_nombre
                   FROM tareas_historial h LEFT JOIN usuarios u ON u.id=h.autor_id
                   WHERE h.id=%s''', (hist_id,), fetch=True)
    if not row:
        return jsonify({'error':'No existe'}), 404
    return jsonify(row[0])

@app.route('/api/tareas/<int:task_id>/historial.csv', methods=['GET'])
@login_required
def api_historial_csv(task_id: int):
    tarea = query('SELECT id FROM tareas WHERE id=%s', (task_id,), fetch=True)
    if not tarea:
        return (jsonify({'error':'No existe'}), 404)
    tipo = request.args.get('tipo')
    allowed_tipos = {None,'comentario','creacion','actualizacion','finalizacion','cambio_estado','cambio_prioridad','reasignacion','cambio_proyecto'}
    if tipo not in allowed_tipos:
        return jsonify({'error':'Tipo inválido'}), 400
    where = ''
    params = [task_id]
    if tipo:
        where = ' AND h.tipo=%s'
        params.append(tipo)
    rows = query('''SELECT h.id, h.tipo, h.descripcion, h.creado_en, h.autor_id, u.nombre AS autor_nombre
                    FROM tareas_historial h LEFT JOIN usuarios u ON u.id=h.autor_id
                    WHERE h.id_tarea=%s''' + where + ' ORDER BY h.creado_en, h.id', tuple(params), fetch=True)
    import csv, io
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','tipo','descripcion','creado_en','autor_id','autor_nombre'])
    for r in rows:
        writer.writerow([r.get('id'), r.get('tipo'), r.get('descripcion',''), r.get('creado_en'), r.get('autor_id'), r.get('autor_nombre') or ''])
    data = output.getvalue().encode('utf-8')
    from flask import make_response
    resp = make_response(data)
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = f'attachment; filename="historial_tarea_{task_id}.csv"'
    return resp

@app.route('/api/metrics/plan', methods=['GET'])
@login_required
def api_metrics_plan():
    sql = '''SELECT
        SUM(CASE WHEN t.estado='completada' AND t.fecha_planificada IS NOT NULL AND t.fecha_cierre IS NOT NULL AND DATE(t.fecha_cierre) <= t.fecha_planificada THEN 1 ELSE 0 END) AS on_time,
        SUM(CASE WHEN t.estado='completada' AND t.fecha_planificada IS NOT NULL AND t.fecha_cierre IS NOT NULL AND DATE(t.fecha_cierre) > t.fecha_planificada THEN 1 ELSE 0 END) AS late_done,
        SUM(CASE WHEN t.estado<>'completada' AND t.fecha_planificada IS NOT NULL AND t.fecha_planificada < CURDATE() THEN 1 ELSE 0 END) AS late_open,
        SUM(CASE WHEN t.fecha_planificada IS NOT NULL THEN 1 ELSE 0 END) AS total_planificadas
        FROM tareas t'''
    row = query(sql, fetch=True)[0]
    # Convertir posibles Decimal a int
    total = int(row['total_planificadas'] or 0)
    on_time = int(row['on_time'] or 0)
    late_done = int(row['late_done'] or 0)
    late_open = int(row['late_open'] or 0)
    late_total = late_done + late_open
    pct_on_time = round((on_time / total * 100.0), 2) if total else 0.0
    pct_late_total = round((late_total / total * 100.0), 2) if total else 0.0
    return jsonify({
        'on_time': on_time,
        'late_done': late_done,
        'late_open': late_open,
        'total_planificadas': total,
        'pct_on_time': pct_on_time,
        'pct_late_total': pct_late_total,
    })


@app.route('/api/proyectos', methods=['GET'])
@login_required
def api_listar_proyectos():
    rows = query("SELECT p.id, p.nombre, p.categoria, COUNT(t.id) AS total_tareas FROM proyectos p LEFT JOIN tareas t ON t.id_proyecto=p.id GROUP BY p.id,p.nombre,p.categoria ORDER BY p.nombre", fetch=True)
    return jsonify(rows)


@app.route('/api/tareas/<int:task_id>', methods=['PATCH'])
@login_required
def api_update_task(task_id: int):
    data = request.get_json(silent=True) or {}
    fields = {}
    allowed_status = {"pendiente", "en_progreso", "completada", "bloqueada"}
    allowed_priority = {"baja", "media", "alta", "critica"}
    if 'estado' in data and data['estado'] in allowed_status:
        fields['estado'] = data['estado']
    if 'prioridad' in data and data['prioridad'] in allowed_priority:
        fields['prioridad'] = data['prioridad']
    if 'descripcion' in data and isinstance(data['descripcion'], str):
        fields['descripcion'] = data['descripcion'][:500]
    if 'titulo' in data and isinstance(data['titulo'], str) and data['titulo'].strip():
        fields['titulo'] = data['titulo'].strip()[:200]
    if 'id_proyecto' in data and str(data['id_proyecto']).isdigit():
        pr = query('SELECT id FROM proyectos WHERE id=%s', (data['id_proyecto'],), fetch=True)
        if pr:
            fields['id_proyecto'] = int(data['id_proyecto'])
    for f in ('fecha_vencimiento','fecha_planificada'):
        if f in data:
            val = data[f]
            if val in (None, ''):
                fields[f] = None
            else:
                try:
                    datetime.strptime(val, '%Y-%m-%d')
                    fields[f] = val
                except ValueError:
                    return jsonify({'error': f'Formato de fecha inválido en {f} (YYYY-MM-DD)'}), 400
    asignados_ids = None
    if 'asignados' in data and isinstance(data['asignados'], list):
        asignados_ids = [int(x) for x in data['asignados'] if str(x).isdigit()]
    if not fields and asignados_ids is None:
        return jsonify({'error': 'Sin cambios válidos'}), 400
    owner = query('SELECT id_usuario, estado, prioridad, id_proyecto FROM tareas WHERE id=%s', (task_id,), fetch=True)
    if not owner:
        return jsonify({'error': 'No existe'}), 404
    try:
        session_uid = int(session['user_id'])
    except Exception:
        session_uid = session.get('user_id')
    if owner[0]['id_usuario'] != session_uid and session.get('role') not in ('responsable','administrador'):
        return jsonify({'error': 'Forbidden'}), 403
    uid = session.get('user_id')
    status_was_completed = ('estado' in fields and fields['estado'] == 'completada')
    prev_asig_rows = query('SELECT id_usuario FROM tareas_asignaciones WHERE id_tarea=%s', (task_id,), fetch=True)
    prev_asig = {r['id_usuario'] for r in prev_asig_rows}
    if fields:
        old_estado = owner[0]['estado']
        old_prioridad = owner[0]['prioridad']
        old_proyecto = owner[0]['id_proyecto']
        set_clause = ', '.join(f"{k}=%s" for k in fields.keys()) + (', fecha_cierre=NOW()' if status_was_completed else '')
        params = list(fields.values()) + [task_id]
        query(f'UPDATE tareas SET {set_clause} WHERE id=%s', tuple(params))
        if 'estado' in fields and fields['estado'] != old_estado and not status_was_completed:
            log_history(task_id, 'cambio_estado', f"Estado: {old_estado} -> {fields['estado']}", uid)
        if 'prioridad' in fields and fields['prioridad'] != old_prioridad:
            log_history(task_id, 'cambio_prioridad', f"Prioridad: {old_prioridad} -> {fields['prioridad']}", uid)
        if 'id_proyecto' in fields and int(fields['id_proyecto']) != old_proyecto:
            log_history(task_id, 'cambio_proyecto', f"Proyecto cambiado (id {old_proyecto} -> {fields['id_proyecto']})", uid)
        if asignados_ids is not None:
            new_set = set(asignados_ids)
            added = new_set - prev_asig
            removed = prev_asig - new_set
            if added or removed:
                ids_all = list(added | removed)
                id_map = {}
                if ids_all:
                    placeholders = ','.join(['%s']*len(ids_all))
                    rows_users = query(f"SELECT id, nombre FROM usuarios WHERE id IN ({placeholders})", tuple(ids_all), fetch=True)
                    id_map = {r['id']: r['nombre'] for r in rows_users}
                for a in added:
                    log_history(task_id, 'reasignacion', f"Asignado: {id_map.get(a,a)}", uid)
                for r in removed:
                    log_history(task_id, 'reasignacion', f"Removido: {id_map.get(r,r)}", uid)
        if status_was_completed:
            log_history(task_id, 'finalizacion', 'Tarea marcada como completada (API)', uid)
    if asignados_ids is not None:
        query('DELETE FROM tareas_asignaciones WHERE id_tarea=%s', (task_id,))
        if asignados_ids:
            values = [(task_id, uid) for uid in set(asignados_ids)]
            query('INSERT INTO tareas_asignaciones (id_tarea, id_usuario) VALUES (%s,%s)', values, many=True)
        if not fields:
            new_set = set(asignados_ids)
            added = new_set - prev_asig
            removed = prev_asig - new_set
            if added or removed:
                ids_all = list(added | removed)
                id_map = {}
                if ids_all:
                    placeholders = ','.join(['%s']*len(ids_all))
                    rows_users = query(f"SELECT id, nombre FROM usuarios WHERE id IN ({placeholders})", tuple(ids_all), fetch=True)
                    id_map = {r['id']: r['nombre'] for r in rows_users}
                cur_uid = session.get('user_id')
                for a in added:
                    log_history(task_id, 'reasignacion', f"Asignado: {id_map.get(a,a)}", cur_uid)
                for r in removed:
                    log_history(task_id, 'reasignacion', f"Removido: {id_map.get(r,r)}", cur_uid)
    if owner[0]['id_usuario'] != session_uid and session.get('role') == 'empleado':
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify({'updated': True, 'changes': fields, 'asignados': asignados_ids})


@app.route('/api/tareas', methods=['POST'])
@login_required
def api_crear_tarea():
    data = request.get_json(silent=True) or {}
    
    titulo = (data.get('titulo') or '').strip()
    if not titulo:
        return jsonify({'error':'Título requerido'}), 400
    descripcion = (data.get('descripcion') or '').strip() or None
    prioridad = data.get('prioridad') if data.get('prioridad') in {"baja","media","alta","critica"} else 'media'
    project_id = data.get('id_proyecto')
    user_id = session['user_id']
    if project_id and str(project_id).isdigit():
        pr = query('SELECT id FROM proyectos WHERE id=%s', (project_id,), fetch=True)
        if not pr:
            return jsonify({'error':'Proyecto inválido'}), 400
        id_proyecto = pr[0]['id']
    else:
        pr = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
        if not pr:
            query('INSERT INTO proyectos (nombre,categoria) VALUES (%s,%s)', ('General','base'))
            pr = query("SELECT id FROM proyectos WHERE LOWER(nombre)='general'", fetch=True)
        id_proyecto = pr[0]['id']
    fecha_venc = data.get('fecha_vencimiento')
    fecha_plan = data.get('fecha_planificada')
    for fval in [('fecha_vencimiento', fecha_venc), ('fecha_planificada', fecha_plan)]:
        if fval[1]:
            try:
                datetime.strptime(fval[1], '%Y-%m-%d')
            except ValueError:
                return jsonify({'error': f'Formato de fecha inválido en {fval[0]}'}), 400
    try:
        new_id = query('''INSERT INTO tareas (titulo, descripcion, estado, prioridad, id_usuario, id_proyecto, fecha_vencimiento, fecha_planificada)
             VALUES (%s,%s,'pendiente',%s,%s,%s,%s,%s)''', (titulo, descripcion, prioridad, user_id, id_proyecto, fecha_venc, fecha_plan))
    except Exception as e:
        return jsonify({'error':'Error al crear tarea'}), 500
    asignados = data.get('asignados')
    if isinstance(asignados, list):
        asignados_ids = [int(x) for x in asignados if str(x).isdigit()]
        if asignados_ids:
            values = [(new_id, uid) for uid in set(asignados_ids)]
            query('INSERT INTO tareas_asignaciones (id_tarea, id_usuario) VALUES (%s,%s)', values, many=True)
    return jsonify({'created': True, 'id': new_id})


@app.route('/debug/routes')
def debug_routes():
    rules = []
    for r in app.url_map.iter_rules():
        rules.append({
            'rule': r.rule,
            'endpoint': r.endpoint,
            'methods': sorted(m for m in r.methods if m not in {'HEAD','OPTIONS'})
        })
    return jsonify({'count': len(rules), 'routes': sorted(rules, key=lambda x: x['rule'])})


@app.route('/debug/calendar')
def debug_calendar():
    info = _calendar_diag('[CALENDAR HTTP]')
    return jsonify(info)


@app.route('/admin/users', methods=['GET'])
@role_required('administrador', 'responsable')
def admin_users():
    rows = query(
        """
        SELECT u.id, u.nombre, u.email, u.activo, u.creado_en, r.nombre_rol AS rol
        FROM usuarios u JOIN roles r ON r.id = u.id_rol
        ORDER BY u.id
        """,
        fetch=True,
    )
    return render_template('users.html', users=rows)


@app.route('/admin/users/<int:user_id>/toggle', methods=['POST'])
@role_required('administrador')
def toggle_user(user_id: int):
    if user_id == session.get('user_id'):
        flash('No puedes cambiar tu propio estado.', 'warning')
        return redirect(url_for('admin_users'))
    row = query('SELECT activo FROM usuarios WHERE id=%s', (user_id,), fetch=True)
    if not row:
        abort(404)
    new_state = 0 if row[0]['activo'] else 1
    query('UPDATE usuarios SET activo=%s WHERE id=%s', (new_state, user_id))
    flash('Estado de usuario actualizado', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/users/<int:user_id>/edit', methods=['POST'])
@role_required('administrador', 'responsable')
def edit_user(user_id: int):
    session_role = session.get('role')
    target_rows = query('''SELECT u.id, r.nombre_rol AS rol FROM usuarios u JOIN roles r ON r.id = u.id_rol WHERE u.id=%s''', (user_id,), fetch=True)
    if not target_rows:
        abort(404)
    target_role_name = target_rows[0]['rol']
    editing_self = (user_id == session.get('user_id'))

    if session_role == 'responsable' and target_role_name == 'administrador':
        flash('No puedes editar cuentas de administradores.', 'danger')
        return redirect(url_for('admin_users'))
    if editing_self:
        allow_role_change = False
    else:
        allow_role_change = (session_role == 'administrador')

    nombre = request.form.get('nombre', '').strip()
    email = (request.form.get('email', '') or '').strip().lower()
    rol_param = request.form.get('rol')
    raw_password = request.form.get('password', '').strip()
    if not nombre:
        flash('Nombre requerido', 'warning')
        return redirect(url_for('admin_users'))
    if not email:
        flash('Email requerido', 'warning')
        return redirect(url_for('admin_users'))
    corp_domain = os.getenv('EMAIL_DOMAIN')
    if corp_domain and '@' not in email:
        email = f"{email}@{corp_domain.lstrip('@').lower()}"
    dup = query('SELECT id FROM usuarios WHERE LOWER(email)=LOWER(%s) AND id<>%s', (email, user_id), fetch=True)
    if dup:
        flash('Ya existe otro usuario con ese email', 'danger')
        return redirect(url_for('admin_users'))

    role_id = None
    if allow_role_change and rol_param:
        r = query('SELECT id FROM roles WHERE nombre_rol=%s', (rol_param,), fetch=True)
        if not r:
            flash('Rol inválido', 'danger')
            return redirect(url_for('admin_users'))
        role_id = r[0]['id']

    updates = ['nombre=%s','email=%s']
    params: list[Any] = [nombre, email]
    if role_id is not None:
        updates.append('id_rol=%s')
        params.append(role_id)
    if raw_password:
        try:
            pwd_hash = generate_password_hash(raw_password)
        except Exception:
            flash('Error generando hash de contraseña', 'danger')
            return redirect(url_for('admin_users'))
        updates.append('contrasena=%s')
        params.append(pwd_hash)
    if not updates:
        flash('Nada que actualizar', 'info')
        return redirect(url_for('admin_users'))
    params.append(user_id)
    query('UPDATE usuarios SET ' + ', '.join(updates) + ' WHERE id=%s', tuple(params))
    flash('Usuario actualizado', 'success')
    return redirect(url_for('admin_users'))


@app.route('/api/admin/users/<int:user_id>', methods=['PATCH'])
@role_required('administrador', 'responsable')
def api_edit_user(user_id: int):
    data = request.get_json(silent=True) or {}
    session_role = session.get('role')
    target_rows = query('''SELECT u.id, u.nombre, u.email, u.activo, r.nombre_rol AS rol, u.id_rol FROM usuarios u JOIN roles r ON r.id = u.id_rol WHERE u.id=%s''', (user_id,), fetch=True)
    if not target_rows:
        return jsonify({'error':'not_found'}), 404
    target = target_rows[0]
    target_role_name = target['rol']
    editing_self = (user_id == session.get('user_id'))
    if session_role == 'responsable' and target_role_name == 'administrador':
        return jsonify({'error':'forbidden_admin_edit'}), 403
    allow_role_change = (session_role == 'administrador' and not editing_self)
    nombre = (data.get('nombre') or '').strip()
    email = (data.get('email') or '').strip().lower()
    rol_param = data.get('rol') if isinstance(data.get('rol'), str) else None
    raw_password = (data.get('password') or '').strip()
    if not nombre:
        return jsonify({'error':'nombre_requerido'}), 400
    if not email:
        return jsonify({'error':'email_requerido'}), 400
    corp_domain = os.getenv('EMAIL_DOMAIN')
    if corp_domain and '@' not in email:
        email = f"{email}@{corp_domain.lstrip('@').lower()}"
    dup = query('SELECT id FROM usuarios WHERE LOWER(email)=LOWER(%s) AND id<>%s', (email, user_id), fetch=True)
    if dup:
        return jsonify({'error':'email_duplicado'}), 400
    role_id = None
    if allow_role_change and rol_param:
        r = query('SELECT id FROM roles WHERE nombre_rol=%s', (rol_param,), fetch=True)
        if not r:
            return jsonify({'error':'rol_invalido'}), 400
        role_id = r[0]['id']
    updates = ['nombre=%s','email=%s']
    params: list[Any] = [nombre, email]
    if role_id is not None:
        updates.append('id_rol=%s')
        params.append(role_id)
        target_role_name = rol_param  # actualizar para respuesta
    if raw_password:
        try:
            pwd_hash = generate_password_hash(raw_password)
        except Exception:
            return jsonify({'error':'hash_error'}), 500
        updates.append('contrasena=%s')
        params.append(pwd_hash)
    params.append(user_id)
    query('UPDATE usuarios SET ' + ', '.join(updates) + ' WHERE id=%s', tuple(params))
    updated = {
        'id': user_id,
        'nombre': nombre,
        'email': email,
        'rol': target_role_name,
        'self': editing_self,
        'rol_cambiado': allow_role_change and role_id is not None
    }
    return jsonify({'updated': True, 'user': updated})


@app.route('/api/admin/users/<int:user_id>/toggle', methods=['POST'])
@role_required('administrador')
def api_toggle_user(user_id: int):
    if user_id == session.get('user_id'):
        return jsonify({'error':'no_auto_toggle'}), 400
    row = query('SELECT activo FROM usuarios WHERE id=%s', (user_id,), fetch=True)
    if not row:
        return jsonify({'error':'not_found'}), 404
    new_state = 0 if row[0]['activo'] else 1
    query('UPDATE usuarios SET activo=%s WHERE id=%s', (new_state, user_id))
    return jsonify({'toggled': True, 'id': user_id, 'activo': bool(new_state)})


@app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@role_required('administrador')
def delete_user(user_id: int):
    if user_id == session.get('user_id'):
        flash('No puedes eliminar tu propia cuenta.', 'warning')
        return redirect(url_for('admin_users'))
    rows = query('SELECT u.id, r.nombre_rol AS rol FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE u.id=%s', (user_id,), fetch=True)
    if not rows:
        flash('Usuario no encontrado', 'warning')
        return redirect(url_for('admin_users'))
    role_name = rows[0]['rol']
    if role_name == 'administrador':
        admins = query("SELECT COUNT(*) c FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE r.nombre_rol='administrador'", None, fetch=True)
        if admins and admins[0]['c'] <= 1:
            flash('Debe existir al menos un administrador.', 'danger')
            return redirect(url_for('admin_users'))
    try:
        query('DELETE FROM usuarios WHERE id=%s', (user_id,))
        flash('Usuario eliminado', 'success')
    except Exception:
        flash('Error eliminando usuario', 'danger')
    return redirect(url_for('admin_users'))


@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@role_required('administrador')
def api_delete_user(user_id: int):
    if user_id == session.get('user_id'):
        return jsonify({'error': 'self_delete_forbidden'}), 400
    rows = query('SELECT u.id, r.nombre_rol AS rol FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE u.id=%s', (user_id,), fetch=True)
    if not rows:
        return jsonify({'error': 'not_found'}), 404
    role_name = rows[0]['rol']
    if role_name == 'administrador':
        admins = query("SELECT COUNT(*) c FROM usuarios u JOIN roles r ON r.id=u.id_rol WHERE r.nombre_rol='administrador'", None, fetch=True)
        if admins and admins[0]['c'] <= 1:
            return jsonify({'error': 'last_admin_forbidden'}), 400
    query('DELETE FROM usuarios WHERE id=%s', (user_id,))
    return jsonify({'deleted': True, 'id': user_id})


@app.route('/export/csv', methods=['GET'])
@login_required
def export_csv():
    session_user_id = session['user_id']
    role = session.get('role')
    target_user_param = request.args.get('user')
    view_all_flag = request.args.get('view_all') == '1'
    estado = request.args.get('estado')
    project = request.args.get('project')
    q = request.args.get('q', '').strip()
    prioridad_filtro = request.args.get('prioridad')
    show_completed_flag = request.args.get('show_completed') == '1'
    order = request.args.get('order', 'prioridad_desc')

    order_map = {
        'prioridad_desc': 't.prioridad DESC, t.creado_en DESC',
        'prioridad_asc': 't.prioridad ASC, t.creado_en DESC',
        'fecha_desc': 't.creado_en DESC',
        'fecha_asc': 't.creado_en ASC',
        'titulo_asc': 't.titulo ASC',
        'titulo_desc': 't.titulo DESC',
    }
    order_clause = order_map.get(order, 't.prioridad DESC, t.creado_en DESC')

    show_all_users = (
        (role in ('administrador', 'responsable') and target_user_param == 'all') or view_all_flag
    )
    params: list[Any] = []
    base = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto JOIN usuarios u ON u.id=t.id_usuario WHERE 1=1"]
    if not show_all_users:
        base.append("AND t.id_usuario=%s")
        params.append(session_user_id)
    if show_all_users and target_user_param and target_user_param.isdigit() and target_user_param != 'all':
        base.append("AND t.id_usuario=%s")
        params.append(int(target_user_param))

    if estado and estado in {"pendiente", "en_progreso", "bloqueada", "completada"}:
        base.append("AND t.estado=%s")
        params.append(estado)
    else:
        if show_completed_flag:
            base.append("AND t.estado IN ('pendiente','en_progreso','bloqueada','completada')")
        else:
            base.append("AND t.estado IN ('pendiente','en_progreso','bloqueada')")

    if project and project.isdigit():
        base.append("AND t.id_proyecto=%s")
        params.append(int(project))
    if prioridad_filtro and prioridad_filtro in {"baja","media","alta","critica"}:
        base.append("AND t.prioridad=%s")
        params.append(prioridad_filtro)
    if q:
        like = f"%{q}%"
        base.append("AND (t.titulo LIKE %s OR t.descripcion LIKE %s)")
        params.extend([like, like])

    sql = (
        "SELECT t.titulo, t.descripcion, t.estado, t.prioridad, p.nombre AS proyecto, u.nombre AS usuario, u.email AS usuario_email, t.creado_en, t.fecha_vencimiento "
        + " ".join(base)
        + f" ORDER BY {order_clause}"
    )
    tareas = query(sql, tuple(params), fetch=True)

    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(["titulo", "descripcion", "estado", "prioridad", "proyecto", "usuario", "usuario_email", "creado_en", "fecha_vencimiento"])
    state_counts: dict[str,int] = {}
    for t in tareas:
        estado_val = t.get('estado','')
        state_counts[estado_val] = state_counts.get(estado_val, 0) + 1
        writer.writerow([
            t.get('titulo',''),
            (t.get('descripcion') or '').replace('\r',' ').replace('\n',' ').strip(),
            estado_val,
            t.get('prioridad',''),
            t.get('proyecto',''),
            t.get('usuario',''),
            t.get('usuario_email',''),
            t.get('creado_en',''),
            t.get('fecha_vencimiento','') or ''
        ])
    if tareas:
        writer.writerow([])
        writer.writerow(["RESUMEN ESTADOS"])
        total_export = 0
        for est in sorted(state_counts.keys()):
            writer.writerow([est, state_counts[est]])
            total_export += state_counts[est]
        writer.writerow(["TOTAL", total_export])
    data_str = output.getvalue()
    today_str = datetime.now().strftime('%Y-%m-%d')
    filename = f'Tareas_{today_str}.csv'
    data_bytes = data_str.encode('utf-8-sig')
    resp = make_response(data_bytes)
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    resp.headers['Pragma'] = 'no-cache'
    return resp


@app.errorhandler(403)
def forbidden(e): 
    return (render_template('index.html', message='Acceso prohibido'), 403)


@app.errorhandler(404)
def not_found(e): 
    wants_json = request.path.startswith('/api') or 'application/json' in request.headers.get('Accept', '')
    if wants_json:
        return (jsonify({"error": "No encontrado", "path": request.path}), 404)
    return (render_template('404.html', path=request.path), 404)


if __name__ == '__main__':
    try:
        _ = any(r.rule == '/calendar' for r in app.url_map.iter_rules())
    except Exception:
        pass
    app.run(debug=True, use_reloader=False, port=80)