// movido y completado desde diagnostico_reparacion.sql
-- (ver versión original para comentarios detallados)
SET NAMES utf8mb4;
SET @DB_NAME := 'gestion_tareas';
CREATE DATABASE IF NOT EXISTS `gestion_tareas`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_spanish_ci;
USE `gestion_tareas`;
CREATE TABLE IF NOT EXISTS roles (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre_rol VARCHAR(50) NOT NULL UNIQUE,
  creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;
CREATE TABLE IF NOT EXISTS usuarios (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(100) NOT NULL,
  email VARCHAR(191) NOT NULL UNIQUE,
  contrasena VARCHAR(255) NOT NULL,
  id_rol INT UNSIGNED NOT NULL,
  activo TINYINT(1) NOT NULL DEFAULT 1,
  creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_usuarios_roles FOREIGN KEY (id_rol) REFERENCES roles(id)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;
CREATE TABLE IF NOT EXISTS proyectos (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(150) NOT NULL,
  categoria VARCHAR(100) NULL,
  creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_proyectos_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;
CREATE TABLE IF NOT EXISTS tareas (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  titulo VARCHAR(200) NOT NULL,
  descripcion TEXT NULL,
  estado ENUM('pendiente','en_progreso','completada','bloqueada') NOT NULL DEFAULT 'pendiente',
  prioridad ENUM('baja','media','alta','critica') NOT NULL DEFAULT 'media',
  id_usuario INT UNSIGNED NOT NULL,
  id_proyecto INT UNSIGNED NOT NULL,
  fecha_vencimiento DATE NULL,
  creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_tareas_usuarios FOREIGN KEY (id_usuario) REFERENCES usuarios(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_tareas_proyectos FOREIGN KEY (id_proyecto) REFERENCES proyectos(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;
CREATE INDEX IF NOT EXISTS idx_tareas_estado ON tareas(estado);
CREATE INDEX IF NOT EXISTS idx_tareas_prioridad ON tareas(prioridad);
CREATE INDEX IF NOT EXISTS idx_tareas_usuario ON tareas(id_usuario);
CREATE INDEX IF NOT EXISTS idx_tareas_proyecto ON tareas(id_proyecto);
INSERT IGNORE INTO roles (nombre_rol) VALUES ('administrador'),('responsable'),('empleado');
INSERT INTO proyectos (nombre, categoria)
SELECT 'General','base'
WHERE NOT EXISTS (SELECT 1 FROM proyectos WHERE LOWER(nombre)='general');
SET @fpf := (SELECT COUNT(*) FROM information_schema.columns
             WHERE table_schema = DATABASE()
               AND table_name='tareas'
               AND column_name='fecha_planificada');
SET @sql_alter_fp := IF(@fpf=0,
    'ALTER TABLE tareas ADD COLUMN fecha_planificada DATE NULL AFTER fecha_vencimiento',
    'SELECT "[INFO] Columna fecha_planificada ya existe"');
PREPARE stmt FROM @sql_alter_fp; EXECUTE stmt; DEALLOCATE PREPARE stmt;
CREATE TABLE IF NOT EXISTS tareas_asignaciones (
  id_tarea   INT UNSIGNED NOT NULL,
  id_usuario INT UNSIGNED NOT NULL,
  PRIMARY KEY (id_tarea, id_usuario),
  CONSTRAINT fk_ta_tarea FOREIGN KEY (id_tarea) REFERENCES tareas(id)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_ta_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios(id)
    ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;
SET @idx_ta_usuario := (SELECT COUNT(*) FROM information_schema.statistics
                        WHERE table_schema = DATABASE()
                          AND table_name='tareas_asignaciones'
                          AND index_name='idx_ta_usuario');
SET @sql_idx := IF(@idx_ta_usuario=0,
    'CREATE INDEX idx_ta_usuario ON tareas_asignaciones(id_usuario)',
    'SELECT "[INFO] idx_ta_usuario ya existe"');
PREPARE stmt2 FROM @sql_idx; EXECUTE stmt2; DEALLOCATE PREPARE stmt2;
SET @general_id := (SELECT id FROM proyectos WHERE LOWER(nombre)='general' LIMIT 1);
UPDATE tareas t
LEFT JOIN proyectos p ON p.id = t.id_proyecto
SET t.id_proyecto = @general_id
WHERE p.id IS NULL;
DELETE ta FROM tareas_asignaciones ta
LEFT JOIN tareas t ON t.id = ta.id_tarea
WHERE t.id IS NULL;
DELETE ta FROM tareas_asignaciones ta
LEFT JOIN usuarios u ON u.id = ta.id_usuario
WHERE u.id IS NULL;
SELECT 'estructura_tablas' AS seccion, table_name, engine, table_rows
FROM information_schema.tables
WHERE table_schema = DATABASE()
ORDER BY table_name;
SELECT 'columnas_tareas' AS seccion, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE
FROM information_schema.columns
WHERE table_schema = DATABASE() AND table_name='tareas'
  AND COLUMN_NAME IN ('titulo','estado','prioridad','fecha_vencimiento','fecha_planificada');
SELECT 'indices_tareas' AS seccion, INDEX_NAME, COLUMN_NAME, NON_UNIQUE
FROM information_schema.statistics
WHERE table_schema = DATABASE() AND table_name='tareas'
ORDER BY INDEX_NAME, SEQ_IN_INDEX;
SELECT 'tabla_tareas_asignaciones' AS seccion, COUNT(*) AS existe
FROM information_schema.tables
WHERE table_schema = DATABASE() AND table_name='tareas_asignaciones';
SELECT 'roles' AS seccion, id, nombre_rol FROM roles ORDER BY id;
SELECT 'proyecto_general' AS seccion, id, nombre FROM proyectos WHERE LOWER(nombre)='general';
SELECT 'tareas_usuario_inexistente' AS seccion, t.id, t.id_usuario
FROM tareas t LEFT JOIN usuarios u ON u.id = t.id_usuario
WHERE u.id IS NULL
UNION ALL
SELECT 'tareas_proyecto_inexistente', t.id, t.id_proyecto
FROM tareas t LEFT JOIN proyectos p ON p.id = t.id_proyecto
WHERE p.id IS NULL;
SELECT 'resumen_asignaciones' AS seccion, ta.id_tarea, COUNT(*) AS num_usuarios
FROM tareas_asignaciones ta
GROUP BY ta.id_tarea
ORDER BY ta.id_tarea
LIMIT 50;
SELECT 'ultimas_tareas' AS seccion, id, titulo, estado, prioridad, fecha_vencimiento, fecha_planificada, creado_en
FROM tareas ORDER BY id DESC LIMIT 20;
SELECT 'prioridades_invalidas' AS seccion, prioridad, COUNT(*) c
FROM tareas WHERE prioridad NOT IN ('baja','media','alta','critica') GROUP BY prioridad;
SELECT 'estados_invalidos' AS seccion, estado, COUNT(*) c
FROM tareas WHERE estado NOT IN ('pendiente','en_progreso','completada','bloqueada') GROUP BY estado;
SELECT 'consulta_mes_ejemplo' AS seccion,
       t.id, t.titulo, t.estado, t.prioridad, p.nombre AS proyecto,
       t.creado_en, t.fecha_vencimiento, t.fecha_planificada
FROM tareas t
JOIN proyectos p ON p.id = t.id_proyecto
WHERE (t.id_usuario = (SELECT id FROM usuarios ORDER BY id LIMIT 1)
       OR t.id IN (SELECT id_tarea FROM tareas_asignaciones WHERE id_usuario=(SELECT id FROM usuarios ORDER BY id LIMIT 1)))
  AND (
        (t.fecha_vencimiento IS NOT NULL AND DATE(t.fecha_vencimiento) BETWEEN DATE_FORMAT(CURDATE(), '%Y-%m-01') AND LAST_DAY(CURDATE()))
        OR (t.fecha_vencimiento IS NULL AND DATE(t.creado_en) BETWEEN DATE_FORMAT(CURDATE(), '%Y-%m-01') AND LAST_DAY(CURDATE()))
      )
ORDER BY t.creado_en ASC
LIMIT 100;
SELECT 'FIN_DIAGNOSTICO' AS marcador, NOW() AS timestamp;
