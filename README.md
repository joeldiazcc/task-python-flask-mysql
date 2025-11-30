# 📦 Gestión de Tareas
Este proyecto fue desarrollado con **Flask** versión 2.3.0+, utilizando **Python 3.13** y **MySQL**.

## 🚀 Descripción del Proyecto
Aplicación para gestionar tareas de manera dinámica y segura, trabajando sobre una base de datos MySQL. Incluye funcionalidades de autenticación, gestión de usuarios con roles (administrador, responsable, empleado), proyectos, historial de cambios y calendario de tareas.

## 🛠️ Requisitos Previos
- Python 3.9 o superior (recomendado 3.13)
- MySQL 8.0+ o MariaDB 10.5+
- pip (gestor de paquetes de Python)

## ⚙️ Instalación

### 1. Clonar el repositorio
```bash
git clone https://github.com/joeldiazcc/task-python-flask-mysql
cd APP-GESTION-DE-TAREAS
```

### 2. Crear un entorno virtual
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Instalar dependencias
```powershell
pip install -r requirements.txt
```

### 4. Configurar base de datos
Crear un archivo `.env` en la raíz del proyecto con la siguiente configuración:
```env
DB_HOST=localhost
DB_USER=tu_usuario
DB_PASSWORD=tu_contraseña
DB_NAME=gestion_tareas
DB_PORT=3306
FLASK_SECRET=clave-secreta-cambiar-en-produccion
EMAIL_DOMAIN=aquiponestudominio
```

### 5. Inicializar la base de datos
```powershell
python others/init_db.py
```

### 6. (Opcional) Cargar datos de ejemplo
```powershell
python scripts/seed/seed_realistic_data.py
```

## 🚀 Servidor de Desarrollo
Ejecuta el siguiente comando para iniciar un servidor de desarrollo:
```powershell
python app.py
```
Navega a `http://localhost/`. La aplicación se recargará automáticamente si cambias alguno de los archivos fuente.

Alternativamente, puedes usar el script por lotes:
```powershell
.\start_project.bat
```

## 🧪 Ejecución de Pruebas
Ejecuta las pruebas unitarias con pytest:
```powershell
pytest tests/
```

Para ejecutar pruebas específicas:
```powershell
pytest tests/test_unit_core.py
pytest tests/test_api_tasks_negative.py
```

Para ver cobertura de código:
```powershell
pytest --cov=. --cov-report=html
```

## 📂 Estructura del Proyecto
```
APP-GESTION-DE-TAREAS/
├── app.py                      # Aplicación principal Flask
├── config.py                   # Configuración de conexión a MySQL
├── requirements.txt            # Dependencias del proyecto
├── start_project.bat           # Script de inicio rápido
├── README.md                   # Este archivo
├── .env                        # Variables de entorno (crear manualmente)
├── assets/                     # Recursos estáticos
│   ├── css/
│   │   └── softmanage.css     # Estilos principales
│   ├── images/                # Imágenes del proyecto
│   └── js/
│       ├── sm-common.js       # JavaScript compartido
│       └── sm-core.js         # Funcionalidad principal JS
├── components/                 # Componentes modulares
│   └── calmod/                # Módulo de calendario
│       ├── __init__.py
│       └── routes.py          # Rutas del calendario
├── others/                     # Scripts auxiliares (legacy)
│   ├── init_db.py             # Inicialización de BD
│   ├── seed_realistic_data.py # Datos de ejemplo
│   ├── enhance_data.py        # Mejoras de datos
│   └── schema.sql             # Esquema SQL
├── scripts/                    # Scripts organizados
│   ├── dev/                   # Desarrollo
│   │   ├── run_dev.ps1        # Servidor de desarrollo
│   │   └── show_routes.py     # Listar rutas
│   ├── maintenance/           # Mantenimiento
│   │   ├── init_db.py
│   │   ├── enhance_data.py
│   │   └── list_users.py
│   ├── seed/                  # Datos de prueba
│   │   └── seed_realistic_data.py
│   └── sql/                   # Scripts SQL
│       ├── schema.sql
│       └── diagnostico_reparacion.sql
├── tests/                      # Pruebas automatizadas
│   ├── conftest.py            # Configuración de pytest
│   ├── test_unit_core.py      # Pruebas unitarias
│   ├── test_api_tasks_negative.py
│   ├── test_users_roles.py
│   ├── test_export.py
│   └── test_interface_extended.py
└── views/                      # Plantillas HTML
    ├── index.html             # Página de inicio/login
    ├── tasks.html             # Gestión de tareas
    ├── users.html             # Administración de usuarios
    ├── projects.html          # Gestión de proyectos
    ├── calendar.html          # Vista de calendario mensual
    ├── calendar_week.html     # Vista de calendario semanal
    ├── privacidad.html        # Aviso de privacidad
    ├── new_user.html          # Formulario de nuevo usuario
    ├── 404.html               # Página de error
    ├── _navbar.html           # Barra de navegación
    ├── _footer.html           # Pie de página
    └── _task_form_fields.html # Campos de formulario de tareas
```

## 🌟 Características

### 👥 Gestión de Usuarios
- **Autenticación**: Registro e inicio de sesión seguro con hash de contraseñas
- **Roles**: Administrador, Responsable, Empleado con permisos diferenciados
- **Administración**: Crear, editar, activar/desactivar usuarios
- **Validación**: Email corporativo, políticas de contraseña

### ✅ Gestión de Tareas
- **CRUD completo**: Crear, leer, actualizar y eliminar tareas
- **Estados**: Pendiente, En Progreso, Bloqueada, Completada
- **Prioridades**: Baja, Media, Alta, Crítica
- **Filtros avanzados**: Por estado, proyecto, prioridad, usuario
- **Búsqueda**: Búsqueda por título en tiempo real
- **Exportación**: Exportar a CSV con filtros aplicados
- **Fechas**: Fecha de vencimiento, fecha planificada, fecha de cierre
- **Asignaciones múltiples**: Asignar tareas a varios usuarios
- **Edición inline**: Editar título y descripción directamente en las tarjetas

### 📊 Gestión de Proyectos
- **Categorías**: Clasificación de proyectos
- **Contador de tareas**: Ver tareas por proyecto
- **Protección**: El proyecto "General" no se puede eliminar
- **Reasignación**: Mover tareas al proyecto General al eliminar

### 📅 Calendario
- **Vistas**: Mensual y semanal
- **Indicadores**: Tareas por día con códigos de color según prioridad
- **Navegación**: Por mes/semana con visualización de fechas planificadas

### 📝 Historial de Cambios
- **Auditoría completa**: Registro de todos los cambios en tareas
- **Tipos de eventos**: Creación, actualización, cambio de estado, prioridad, reasignación, comentarios
- **Comentarios**: Sistema de comentarios con edición y eliminación
- **Exportación**: Historial a CSV
- **Filtros**: Por tipo de evento

### 📈 API REST
- Endpoints JSON para integración
- Gestión completa de tareas, usuarios y proyectos
- Métricas de cumplimiento de planificación
- Respuestas estandarizadas

### 🔒 Seguridad
- Autenticación por sesión
- Control de acceso basado en roles
- Hash seguro de contraseñas (Werkzeug)
- Sanitización de entradas
- Protección contra inyección SQL (consultas parametrizadas)

## 📝 Descripción de las Tablas de la Base de Datos

### 📋 Tabla `usuarios`
| Columna        | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|----------------|-----------------|------|-------|----------------|----------------|
| id             | INT UNSIGNED    | NO   | PRI   | NULL           | auto_increment |
| nombre         | VARCHAR(100)    | NO   |       | NULL           |                |
| email          | VARCHAR(150)    | NO   | UNI   | NULL           |                |
| contrasena     | VARCHAR(255)    | YES  |       | NULL           |                |
| id_rol         | INT UNSIGNED    | NO   | MUL   | 3              |                |
| activo         | TINYINT(1)      | NO   |       | 1              |                |
| creado_en      | TIMESTAMP       | NO   |       | CURRENT_TIMESTAMP |             |

### 📋 Tabla `roles`
| Columna        | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|----------------|-----------------|------|-------|----------------|----------------|
| id             | INT UNSIGNED    | NO   | PRI   | NULL           | auto_increment |
| nombre_rol     | VARCHAR(50)     | NO   | UNI   | NULL           |                |

**Roles predefinidos**: `administrador`, `responsable`, `empleado`

### 📋 Tabla `proyectos`
| Columna        | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|----------------|-----------------|------|-------|----------------|----------------|
| id             | INT UNSIGNED    | NO   | PRI   | NULL           | auto_increment |
| nombre         | VARCHAR(100)    | NO   | UNI   | NULL           |                |
| categoria      | VARCHAR(50)     | YES  |       | NULL           |                |
| creado_en      | TIMESTAMP       | NO   |       | CURRENT_TIMESTAMP |             |

### 📋 Tabla `tareas`
| Columna            | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|--------------------|-----------------|------|-------|----------------|----------------|
| id                 | INT UNSIGNED    | NO   | PRI   | NULL           | auto_increment |
| titulo             | VARCHAR(200)    | NO   |       | NULL           |                |
| descripcion        | TEXT            | YES  |       | NULL           |                |
| estado             | ENUM(...)       | NO   |       | 'pendiente'    |                |
| prioridad          | ENUM(...)       | NO   |       | 'media'        |                |
| id_usuario         | INT UNSIGNED    | NO   | MUL   | NULL           |                |
| id_proyecto        | INT UNSIGNED    | NO   | MUL   | NULL           |                |
| fecha_vencimiento  | DATE            | YES  |       | NULL           |                |
| fecha_planificada  | DATE            | YES  |       | NULL           |                |
| fecha_cierre       | DATETIME        | YES  |       | NULL           |                |
| creado_en          | TIMESTAMP       | NO   |       | CURRENT_TIMESTAMP |             |

**Estados**: `pendiente`, `en_progreso`, `bloqueada`, `completada`  
**Prioridades**: `baja`, `media`, `alta`, `critica`

### 📋 Tabla `tareas_asignaciones`
| Columna        | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|----------------|-----------------|------|-------|----------------|----------------|
| id_tarea       | INT UNSIGNED    | NO   | PRI   | NULL           |                |
| id_usuario     | INT UNSIGNED    | NO   | PRI   | NULL           |                |

**Clave primaria compuesta**: (id_tarea, id_usuario)

### 📋 Tabla `tareas_historial`
| Columna        | Tipo            | Nulo | Clave | Predeterminado | Extra          |
|----------------|-----------------|------|-------|----------------|----------------|
| id             | INT UNSIGNED    | NO   | PRI   | NULL           | auto_increment |
| id_tarea       | INT UNSIGNED    | NO   | MUL   | NULL           |                |
| tipo           | VARCHAR(30)     | NO   |       | NULL           |                |
| descripcion    | TEXT            | YES  |       | NULL           |                |
| autor_id       | INT UNSIGNED    | YES  | MUL   | NULL           |                |
| creado_en      | TIMESTAMP       | NO   |       | CURRENT_TIMESTAMP |             |


## ✨ Autor
Desarrollado por **Joel Felipe Díaz Carissimi**

---