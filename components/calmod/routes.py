from datetime import datetime, date, timedelta
from flask import request, render_template, jsonify, session, redirect, url_for
from flask import make_response
from . import calendar_bp
from typing import Any, Dict, List
from functools import wraps
import os
import sys
import csv, io

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped

def safe_query(sql: str, params: tuple | None = None, *, fetch: bool = False):
    app_mod = sys.modules.get('app') or sys.modules.get('__main__')
    if app_mod and hasattr(app_mod, 'query'):
        try:
            return app_mod.query(sql, params, fetch=fetch)
        except Exception as e:
            return [] if fetch else None
    return [] if fetch else None


def _month_range(year: int, month: int):
    first_day = date(year, month, 1)
    if month == 12:
        next_first = date(year + 1, 1, 1)
    else:
        next_first = date(year, month + 1, 1)
    last_day = next_first - timedelta(days=1)
    return first_day, last_day


def _fetch_month_tasks(user_id: int, year: int, month: int, show_completed: bool, criterio: str, q: str | None, project_id: int | None, *, global_view: bool=False, target_user: int | None=None):
    first_day, last_day = _month_range(year, month)
    base_parts = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto", "WHERE 1=1"]
    params: List[Any] = []
    if global_view:
        if target_user:
            base_parts.append("AND t.id_usuario=%s")
            params.append(target_user)
    else:
        base_parts.append("AND (t.id_usuario=%s OR t.id IN (SELECT id_tarea FROM tareas_asignaciones WHERE id_usuario=%s))")
        params.extend([user_id, user_id])
    if not show_completed:
        base_parts.append("AND t.estado <> 'completada'")
    if project_id and isinstance(project_id, int):
        base_parts.append("AND t.id_proyecto=%s")
        params.append(project_id)
    if q:
        like = f"%{q}%"
        base_parts.append("AND (t.titulo LIKE %s OR t.descripcion LIKE %s OR p.nombre LIKE %s)")
        params.extend([like, like, like])
    sql = ("SELECT t.id, t.titulo, t.estado, t.prioridad, t.creado_en, t.fecha_vencimiento, t.fecha_planificada, t.descripcion, p.nombre AS proyecto "
           + " ".join(base_parts) + " ORDER BY t.creado_en ASC")
    rows = safe_query(sql, tuple(params), fetch=True)
    if rows:
        ids = [r['id'] for r in rows]
        placeholders = ",".join(["%s"] * len(ids))
        asign_rows = safe_query(f"SELECT ta.id_tarea, u.nombre FROM tareas_asignaciones ta JOIN usuarios u ON u.id=ta.id_usuario WHERE ta.id_tarea IN ({placeholders})", tuple(ids), fetch=True)
        amap: Dict[int, list] = {}
        for ar in asign_rows:
            amap.setdefault(ar['id_tarea'], []).append(ar['nombre'])
        for r in rows:
            r['asignados'] = amap.get(r['id'], [])
    days: Dict[int, list] = {d: [] for d in range(1, last_day.day + 1)}
    for r in rows:
        if criterio == 'planificada':
            ref_date = r.get('fecha_planificada') or r.get('creado_en')
        elif criterio == 'vencimiento':
            ref_date = r.get('fecha_vencimiento') or r.get('fecha_planificada') or r.get('creado_en')
        else:
            ref_date = r.get('creado_en')
        if hasattr(ref_date, 'date'):
            refd = ref_date.date() if hasattr(ref_date, 'date') else ref_date
        else:
            refd = date.fromisoformat(str(ref_date)[:10]) if ref_date else first_day
        if refd < first_day:
            r['fuera_rango'] = 'past'
            daynum = 1
        elif refd > last_day:
            r['fuera_rango'] = 'future'
            daynum = last_day.day
        else:
            r['fuera_rango'] = None
            daynum = refd.day
        days.setdefault(daynum, []).append(r)
    return rows, days, first_day, last_day


def _fetch_all_tasks(user_id: int, show_completed: bool, criterio: str, q: str | None, project_id: int | None, *, global_view: bool=False, target_user: int | None=None):
    base_parts = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto", "WHERE 1=1"]
    params: List[Any] = []
    if global_view:
        if target_user:
            base_parts.append("AND t.id_usuario=%s")
            params.append(target_user)
    else:
        base_parts.append("AND (t.id_usuario=%s OR t.id IN (SELECT id_tarea FROM tareas_asignaciones WHERE id_usuario=%s))")
        params.extend([user_id, user_id])
    if not show_completed:
        base_parts.append("AND t.estado <> 'completada'")
    if project_id and isinstance(project_id, int):
        base_parts.append("AND t.id_proyecto=%s")
        params.append(project_id)
    if q:
        like = f"%{q}%"
        base_parts.append("AND (t.titulo LIKE %s OR t.descripcion LIKE %s OR p.nombre LIKE %s)")
        params.extend([like, like, like])
    sql = ("SELECT t.id, t.titulo, t.estado, t.prioridad, t.creado_en, t.fecha_vencimiento, t.fecha_planificada, t.descripcion, p.nombre AS proyecto "
           + " ".join(base_parts) + " ORDER BY t.creado_en ASC")
    rows = safe_query(sql, tuple(params), fetch=True)
    if rows:
        ids = [r['id'] for r in rows]
        placeholders = ",".join(["%s"] * len(ids))
        asign_rows = safe_query(f"SELECT ta.id_tarea, u.nombre FROM tareas_asignaciones ta JOIN usuarios u ON u.id=ta.id_usuario WHERE ta.id_tarea IN ({placeholders})", tuple(ids), fetch=True)
        amap: Dict[int, list] = {}
        for ar in asign_rows:
            amap.setdefault(ar['id_tarea'], []).append(ar['nombre'])
        for r in rows:
            r['asignados'] = amap.get(r['id'], [])
    return rows


@calendar_bp.route('/semana', methods=['GET'])
@login_required
def week_view():
    user_id = session['user_id']
    criterio = request.args.get('criterio', 'vencimiento')
    q = (request.args.get('q') or '').strip() or None
    user_filter_param = request.args.get('user')
    role = session.get('role')
    global_view = False
    target_user = None
    if user_filter_param == 'all':
        global_view = True
    elif user_filter_param and user_filter_param.isdigit():
        target_user = int(user_filter_param)
        if target_user != user_id:
            global_view = True
    project_id = request.args.get('project', type=int)
    show_completed = request.args.get('completed', '0') == '1'
    start_str = request.args.get('start')
    today = date.today()
    if start_str:
        try:
            start = datetime.strptime(start_str, '%Y-%m-%d').date()
        except ValueError:
            start = today - timedelta(days=today.weekday())
    else:
        start = today - timedelta(days=today.weekday())
    start = start - timedelta(days=start.weekday())
    end = start + timedelta(days=6)
    rows = _fetch_all_tasks(user_id, show_completed, criterio, q, project_id, global_view=global_view, target_user=target_user)
    days: Dict[date, list] = {start + timedelta(days=i): [] for i in range(7)}
    for r in rows:
        if criterio == 'planificada':
            ref = r.get('fecha_planificada') or r.get('creado_en')
        elif criterio == 'vencimiento':
            ref = r.get('fecha_vencimiento') or r.get('fecha_planificada') or r.get('creado_en')
        else:
            ref = r.get('creado_en')
        refd = ref.date() if hasattr(ref, 'date') else date.fromisoformat(str(ref)[:10])
        if start <= refd <= end:
            days.setdefault(refd, []).append(r)
    users = safe_query('SELECT id, nombre FROM usuarios WHERE activo=1 ORDER BY nombre', None, fetch=True) or []
    projects = safe_query('SELECT id, nombre FROM proyectos ORDER BY nombre', None, fetch=True) or []
    for dl in days.values():
        dl.sort(key=lambda x: (-(x.get('prioridad')=='critica'), -(x.get('prioridad')=='alta'), -(x.get('prioridad')=='media'), x.get('creado_en')))
    total = sum(len(v) for v in days.values())
    return render_template('calendar_week.html', days=days, start=start, end=end, today=today, criterio=criterio, q=q, project=project_id, show_completed=show_completed, users=users, projects=projects, total=total, date=date, timedelta=timedelta, user_filter=user_filter_param, global_view=global_view, target_user=target_user)

@calendar_bp.route('/', methods=['GET'])
@login_required
def month_view():
    user_id = session['user_id']
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    q = (request.args.get('q') or '').strip() or None
    user_filter_param = request.args.get('user')
    role = session.get('role')
    global_view = False
    target_user = None
    if user_filter_param == 'all':
        global_view = True
    elif user_filter_param and user_filter_param.isdigit():
        target_user = int(user_filter_param)
        if target_user != user_id:
            global_view = True
    project_id = request.args.get('project', type=int)
    today = date.today()
    if not year or not month:
        year, month = today.year, today.month
    show_completed = request.args.get('completed', '0') == '1'
    criterio = request.args.get('criterio', 'vencimiento')
    rows, days, first_day, last_day = _fetch_month_tasks(user_id, year, month, show_completed, criterio, q, project_id, global_view=global_view, target_user=target_user)
    users = safe_query('SELECT id, nombre FROM usuarios WHERE activo=1 ORDER BY nombre', None, fetch=True) or []
    projects = safe_query('SELECT id, nombre FROM proyectos ORDER BY nombre', None, fetch=True) or []
    return render_template('calendar.html', days=days, year=year, month=month, today=today, show_completed=show_completed, total=len(rows), date=date, timedelta=timedelta, criterio=criterio, q=q, project=project_id, users=users, projects=projects, user_filter=user_filter_param, global_view=global_view, target_user=target_user)

@calendar_bp.route('/export.csv', methods=['GET'])
@login_required
def export_month_csv():
    user_id = session['user_id']
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    if not (year and month):
        return jsonify({'error': 'Parámetros year y month requeridos'}), 400
    show_completed = request.args.get('completed', '0') == '1'
    criterio = request.args.get('criterio', 'vencimiento')
    q = (request.args.get('q') or '').strip() or None
    project_id = request.args.get('project', type=int)
    user_filter_param = request.args.get('user')
    role = session.get('role')
    global_view = False
    target_user = None
    if user_filter_param == 'all':
        global_view = True
    elif user_filter_param and user_filter_param.isdigit():
        target_user = int(user_filter_param)
        if target_user != user_id:
            global_view = True
    rows, _, first_day, last_day = _fetch_month_tasks(user_id, year, month, show_completed, criterio, q, project_id, global_view=global_view, target_user=target_user)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','titulo','estado','prioridad','proyecto','creado_en','fecha_vencimiento','fecha_planificada','criterio_ref','asignados'])
    for r in rows:
        if criterio == 'planificada':
            ref = r.get('fecha_planificada') or r.get('creado_en')
        elif criterio == 'vencimiento':
            ref = r.get('fecha_vencimiento') or r.get('fecha_planificada') or r.get('creado_en')
        else:
            ref = r.get('creado_en')
        asignados_str = '/'.join(r.get('asignados') or [])
        writer.writerow([
            r['id'], r['titulo'], r['estado'], r['prioridad'], r['proyecto'],
            r['creado_en'], r.get('fecha_vencimiento'), r.get('fecha_planificada'), ref, asignados_str
        ])
    output.seek(0)
    filename = f"calendario_mes_{year}-{month:02d}_{criterio}.csv"
    resp = make_response(('\ufeff' + output.getvalue()).encode('utf-8'))
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp
@calendar_bp.route('/export-week.csv', methods=['GET'])
@login_required
def export_week_csv():
    user_id = session['user_id']
    start_str = request.args.get('start')
    criterio = request.args.get('criterio', 'vencimiento')
    show_completed = request.args.get('completed', '0') == '1'
    project_id = request.args.get('project', type=int)
    q = (request.args.get('q') or '').strip() or None
    user_filter_param = request.args.get('user')
    role = session.get('role')
    global_view = False
    target_user = None
    if user_filter_param == 'all':
        global_view = True
    elif user_filter_param and user_filter_param.isdigit():
        target_user = int(user_filter_param)
        if target_user != user_id:
            global_view = True
    today = date.today()
    if start_str:
        try:
            start = datetime.strptime(start_str, '%Y-%m-%d').date()
        except ValueError:
            start = today - timedelta(days=today.weekday())
    else:
        start = today - timedelta(days=today.weekday())
    start = start - timedelta(days=start.weekday())
    end = start + timedelta(days=6)
    rows = _fetch_all_tasks(user_id, show_completed, criterio, q, project_id, global_view=global_view, target_user=target_user)
    filtered = []
    for r in rows:
        if criterio == 'planificada':
            ref = r.get('fecha_planificada') or r.get('creado_en')
        elif criterio == 'vencimiento':
            ref = r.get('fecha_vencimiento') or r.get('fecha_planificada') or r.get('creado_en')
        else:
            ref = r.get('creado_en')
        refd = ref.date() if hasattr(ref,'date') else date.fromisoformat(str(ref)[:10])
        if start <= refd <= end:
            filtered.append((r, ref))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','titulo','estado','prioridad','proyecto','creado_en','fecha_vencimiento','fecha_planificada','criterio_ref','asignados'])
    for r, ref in filtered:
        asignados_str = '/'.join(r.get('asignados') or [])
        writer.writerow([r['id'], r['titulo'], r['estado'], r['prioridad'], r['proyecto'], r['creado_en'], r.get('fecha_vencimiento'), r.get('fecha_planificada'), ref, asignados_str])
    output.seek(0)
    filename = f"calendario_semana_{start}_{criterio}.csv"
    resp = make_response(('\ufeff' + output.getvalue()).encode('utf-8'))
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp

@calendar_bp.route('/api', methods=['GET'])
@login_required
def api_calendar_range():
    user_id = session['user_id']
    start = request.args.get('start')
    end = request.args.get('end')
    try:
        start_dt = datetime.strptime(start, '%Y-%m-%d').date() if start else None
    except ValueError:
        start_dt = None
    try:
        end_dt = datetime.strptime(end, '%Y-%m-%d').date() if end else None
    except ValueError:
        end_dt = None
    parts = ["FROM tareas t JOIN proyectos p ON p.id=t.id_proyecto WHERE t.id_usuario=%s"]
    params: List[Any] = [user_id]
    if start_dt and end_dt:
        parts.append("AND ((t.fecha_vencimiento IS NOT NULL AND DATE(t.fecha_vencimiento) BETWEEN %s AND %s) OR (t.fecha_vencimiento IS NULL AND DATE(t.creado_en) BETWEEN %s AND %s))")
        params.extend([start_dt, end_dt, start_dt, end_dt])
    else:
        if start_dt:
            parts.append("AND ((t.fecha_vencimiento IS NOT NULL AND DATE(t.fecha_vencimiento) >= %s) OR (t.fecha_vencimiento IS NULL AND DATE(t.creado_en) >= %s))")
            params.extend([start_dt, start_dt])
        if end_dt:
            parts.append("AND ((t.fecha_vencimiento IS NOT NULL AND DATE(t.fecha_vencimiento) <= %s) OR (t.fecha_vencimiento IS NULL AND DATE(t.creado_en) <= %s))")
            params.extend([end_dt, end_dt])
    sql = "SELECT t.id, t.titulo, t.estado, t.prioridad, t.creado_en, t.fecha_vencimiento, p.nombre AS proyecto " + " ".join(parts) + " ORDER BY t.creado_en ASC"
    rows = safe_query(sql, tuple(params), fetch=True)
    grouped: Dict[str, list] = {}
    for r in rows:
        ref_date = r.get('fecha_vencimiento') or r.get('creado_en')
        key = ref_date.strftime('%Y-%m-%d') if hasattr(ref_date, 'strftime') else str(ref_date)[:10]
        grouped.setdefault(key, []).append(r)
    return jsonify({'days': grouped})


@calendar_bp.route('/api/drag-date', methods=['PATCH'])
@login_required
def api_drag_date():
    data = request.get_json(silent=True) or {}
    task_id = data.get('id')
    new_date = data.get('date')
    criterio = (data.get('criterio') or 'vencimiento').lower()
    if not task_id or not str(task_id).isdigit() or not new_date:
        return jsonify({'error': 'Parámetros inválidos'}), 400
    if criterio not in ('vencimiento','planificada','creacion'):
        return jsonify({'error': 'Criterio inválido'}), 400
    if criterio == 'creacion':
        return jsonify({'error': 'No se puede mover por criterio de creación'}), 400
    try:
        datetime.strptime(new_date, '%Y-%m-%d')
    except ValueError:
        return jsonify({'error': 'Fecha inválida'}), 400
    field = 'fecha_vencimiento' if criterio == 'vencimiento' else 'fecha_planificada'
    app_mod = sys.modules.get('app') or sys.modules.get('__main__')
    if not (app_mod and hasattr(app_mod, 'query')):
        return jsonify({'error': 'Contexto de aplicación no disponible'}), 500
    try:
        app_mod.query(f'UPDATE tareas SET {field}=%s WHERE id=%s', (new_date, task_id))
        rows = app_mod.query('SELECT fecha_vencimiento, fecha_planificada FROM tareas WHERE id=%s', (task_id,), fetch=True)
        row = rows[0] if rows else {}
        return jsonify({
            'updated': True,
            'id': task_id,
            'criterio': criterio,
            'fecha_vencimiento': row.get('fecha_vencimiento'),
            'fecha_planificada': row.get('fecha_planificada')
        })
    except Exception:
        return jsonify({'error': 'No se pudo actualizar'}), 500


@calendar_bp.route('/api/debug-month')
@login_required
def api_debug_month():
    user_id = session['user_id']
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    criterio = request.args.get('criterio', 'vencimiento')
    today = date.today()
    if not year or not month:
        year, month = today.year, today.month
    rows, days, first_day, last_day = _fetch_month_tasks(user_id, year, month, True, criterio, None, None)
    debug = []
    for r in rows:
        if criterio == 'planificada':
            ref = r.get('fecha_planificada') or r.get('creado_en')
        elif criterio == 'vencimiento':
            ref = r.get('fecha_vencimiento') or r.get('fecha_planificada') or r.get('creado_en')
        else:
            ref = r.get('creado_en')
        debug.append({
            'id': r['id'],
            'titulo': r['titulo'],
            'fv': r.get('fecha_vencimiento'),
            'fp': r.get('fecha_planificada'),
            'creado_en': r.get('creado_en'),
            'ref_day': str(ref)[:10],
            'criterio': criterio
        })
    return jsonify({'year': year, 'month': month, 'criterio': criterio, 'total': len(rows), 'tasks': debug})


@calendar_bp.route('/api/debug-owner')
@login_required
def api_debug_owner():
    user_id = session['user_id']
    sql = ("SELECT t.id, t.titulo, t.estado, t.id_usuario, "
        "(SELECT COUNT(*) FROM tareas_asignaciones ta WHERE ta.id_tarea=t.id AND ta.id_usuario=%s) AS asignado_a_mi "
        "FROM tareas t ORDER BY t.creado_en DESC LIMIT 100")
    rows = safe_query(sql, (user_id,), fetch=True) or []
    propios = sum(1 for r in rows if r['id_usuario'] == user_id)
    asignados = sum(1 for r in rows if r['asignado_a_mi'])
    return jsonify({'total_listados': len(rows), 'propios': propios, 'asignados': asignados, 'rows': rows})


@calendar_bp.route('/api/debug-dbinfo')
@login_required
def api_debug_dbinfo():
    dbname = safe_query('SELECT DATABASE() AS db', None, fetch=True)
    tareas_count = safe_query('SELECT COUNT(*) AS c FROM tareas', None, fetch=True)
    asign_count = safe_query('SELECT COUNT(*) AS c FROM tareas_asignaciones', None, fetch=True)
    sample = safe_query('SELECT id, titulo, id_usuario, estado, creado_en FROM tareas ORDER BY id DESC LIMIT 5', None, fetch=True)
    return jsonify({
        'database': (dbname[0]['db'] if dbname else None),
        'tareas_total': (tareas_count[0]['c'] if tareas_count else None),
        'asignaciones_total': (asign_count[0]['c'] if asign_count else None),
        'sample': sample
    })
