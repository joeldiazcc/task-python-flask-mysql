Estructura de scripts utilitarios
=================================

Esta carpeta agrupa todos los scripts y SQL auxiliares que antes estaban dispersos en la raíz u en `others/`.

Subcarpetas:

- seed/          Scripts de carga / generación de datos de ejemplo o realistas.
- maintenance/   Scripts para mantenimiento, inicialización y utilidades de administración.
- sql/           Archivos SQL completos (esquema y diagnóstico/reparación).
- dev/           Herramientas de apoyo en desarrollo (rutas, entorno, comprobaciones rápidas).
  - quick/       Pruebas y verificaciones puntuales (prefijo `_`).

Uso rápido:

1. Inicializar esquema base:
   python scripts/maintenance/init_db.py

2. Sembrar datos de ejemplo básicos:
   python scripts/seed/seed_sample_data.py

3. Sembrar datos más realistas (opcional con extras):
   python scripts/seed/seed_realistic_data.py --extra-per-project 10

4. Mejorar / enriquecer datos existentes:
   python scripts/maintenance/enhance_data.py

5. Listar usuarios:
   python scripts/maintenance/list_users.py --details

6. Consultar rutas Flask registradas:
   python scripts/dev/show_routes.py

7. Scripts rápidos de verificación (no forman parte de tests formales):
   python scripts/dev/quick/_verify_seed.py

Nota: Los scripts están diseñados para ser idempotentes cuando es posible; revisa cada archivo para banderas y opciones adicionales.
