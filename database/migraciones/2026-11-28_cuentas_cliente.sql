-- Cuentas de cliente (v2.14, tabla 22): el turista se registra, entra y ve sus reservas.
-- Para una base que ya existía (Railway con volumen). Se puede correr las veces que sea:
-- cada sentencia revisa si lo suyo ya está hecho (IF NOT EXISTS).
CREATE TABLE IF NOT EXISTS cliente (
  id                   INT UNSIGNED NOT NULL AUTO_INCREMENT,
  correo               VARCHAR(120) NOT NULL,
  hash_contrasena      CHAR(60)     NOT NULL,
  nombres              VARCHAR(80)  NOT NULL,
  apellidos            VARCHAR(80)  NOT NULL,
  telefono             VARCHAR(16)  NULL,
  nacionalidad         CHAR(2)      NULL,
  idioma               ENUM('es','en') NOT NULL DEFAULT 'es',
  correo_confirmado_en DATETIME     NULL,
  activo               BOOLEAN      NOT NULL DEFAULT 1,
  ultimo_acceso        DATETIME     NULL,
  creado_en            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_cliente_correo (correo),
  CONSTRAINT ck_cliente_correo CHECK (correo LIKE '%_@_%._%'),
  CONSTRAINT ck_cliente_nacionalidad CHECK (nacionalidad IS NULL
    OR nacionalidad COLLATE utf8mb4_bin REGEXP '^[A-Z]{2}$'),
  CONSTRAINT ck_cliente_telefono CHECK (telefono IS NULL
    OR telefono REGEXP '^(9[0-9]{8}|[+][0-9]{7,15})$')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_spanish_ci;

ALTER TABLE turista ADD KEY IF NOT EXISTS ix_turista_correo (correo);
ALTER TABLE reserva ADD COLUMN IF NOT EXISTS cliente_id INT UNSIGNED NULL AFTER reprogramada_desde_salida_id;
ALTER TABLE reserva ADD KEY IF NOT EXISTS ix_reserva_cliente (cliente_id);
ALTER TABLE reserva ADD CONSTRAINT fk_reserva_cliente FOREIGN KEY IF NOT EXISTS (cliente_id)
  REFERENCES cliente (id) ON DELETE SET NULL;
