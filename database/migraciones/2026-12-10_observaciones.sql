-- Observaciones de los compañeros (v2.21, 10/12/2026). Para una base que ya existía (Railway con
-- volumen). Se puede correr las veces que sea: cada sentencia revisa si lo suyo ya está hecho.
-- Los datos nuevos (el pueblo Uro, qué incluye cada ruta y la tarifa del menor de 3 años) se
-- escriben solo la primera vez (@nueva): si después el admin los cambia en el panel, no se pisan.
-- La vista v_disponibilidad_salida («Finalizada») se renueva con 02_vistas_triggers.sql, que el
-- arranque en la nube vuelve a pasar después de las migraciones.
SET NAMES utf8mb4 COLLATE utf8mb4_spanish_ci;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ZERO_IN_DATE,NO_ZERO_DATE,NO_ENGINE_SUBSTITUTION';
SET time_zone = '-05:00';

-- 1. Comunidad: el pueblo originario («Uro (habla aimara)»)
SET @nueva = (SELECT COUNT(*) = 0 FROM information_schema.columns
              WHERE table_schema = DATABASE() AND table_name = 'comunidad' AND column_name = 'pueblo');
ALTER TABLE comunidad ADD COLUMN IF NOT EXISTS pueblo VARCHAR(40) NULL AFTER idioma_originario;
UPDATE comunidad SET pueblo = 'Uro' WHERE slug = 'uros' AND @nueva;

-- 2. Ruta: qué incluye el precio y qué se paga aparte (una cosa por línea)
SET @nueva = (SELECT COUNT(*) = 0 FROM information_schema.columns
              WHERE table_schema = DATABASE() AND table_name = 'ruta' AND column_name = 'incluye');
ALTER TABLE ruta ADD COLUMN IF NOT EXISTS incluye TEXT NULL AFTER descripcion;
ALTER TABLE ruta ADD COLUMN IF NOT EXISTS no_incluye TEXT NULL AFTER incluye;
UPDATE ruta SET incluye = CONCAT_WS('\n', IF(incluye_pernocte, 'Transporte en lancha los dos días', 'Transporte en lancha, ida y vuelta'),
                                    'Capitán con licencia y chaleco salvavidas'),
                no_incluye = 'Paseo en balsa de totora (se paga en la isla)'
WHERE @nueva AND codigo IN ('URO-MD', 'URO-TAQ', 'URO-AMA-TAQ', 'LLA-VIV', 'URO-LUQ');
UPDATE ruta SET incluye = CONCAT(incluye, '\nVisita a una isla flotante y a sus familias'),
                no_incluye = CONCAT(no_incluye, '\nComidas, bebidas y artesanías') WHERE @nueva AND codigo = 'URO-MD';
UPDATE ruta SET incluye = CONCAT(incluye, '\nVisita a los Uros y a Taquile\nAlmuerzo comunitario en Taquile'),
                no_incluye = CONCAT(no_incluye, '\nBebidas y artesanías') WHERE @nueva AND codigo = 'URO-TAQ';
UPDATE ruta SET incluye = CONCAT(incluye, '\nVisita a los Uros, Amantaní y Taquile\nUna noche en casa de una familia de Amantaní\nCena y desayuno con la familia'),
                no_incluye = CONCAT(no_incluye, '\nAlmuerzos, bebidas y artesanías') WHERE @nueva AND codigo = 'URO-AMA-TAQ';
UPDATE ruta SET incluye = CONCAT(incluye, '\nVisita a los Uros y a Llachón\nUna noche en casa de una familia de Llachón\nCena y desayuno con la familia'),
                no_incluye = CONCAT(no_incluye, '\nAlmuerzos, bebidas y artesanías') WHERE @nueva AND codigo = 'LLA-VIV';
UPDATE ruta SET incluye = CONCAT(incluye, '\nVisita a los Uros y a Luquina Chico'),
                no_incluye = CONCAT(no_incluye, '\nAlmuerzo, bebidas y artesanías') WHERE @nueva AND codigo = 'URO-LUQ';

-- 3. El menor de 3 años: viaja gratis con un adulto (precio 0), pero va en la lista de pasajeros
ALTER TABLE tipo_pasajero DROP CONSTRAINT IF EXISTS ck_tipo_pasajero_codigo;
ALTER TABLE tipo_pasajero ADD CONSTRAINT ck_tipo_pasajero_codigo CHECK (codigo IN
  ('adulto_nacional','adulto_extranjero','estudiante','nino','adulto_mayor','infante'));
ALTER TABLE tarifa DROP CONSTRAINT IF EXISTS ck_tarifa_precio;
ALTER TABLE tarifa ADD CONSTRAINT ck_tarifa_precio CHECK (precio_base >= 0);
ALTER TABLE reserva_pasajero DROP CONSTRAINT IF EXISTS ck_pasajero_precio;
ALTER TABLE reserva_pasajero ADD CONSTRAINT ck_pasajero_precio CHECK (precio_aplicado >= 0);
SET @nueva = (SELECT COUNT(*) = 0 FROM tipo_pasajero WHERE codigo = 'infante');
INSERT INTO tipo_pasajero (codigo, nombre, edad_minima, edad_maxima)
  SELECT 'infante', 'Menor de 3 años', 0, 2 FROM DUAL WHERE @nueva;
INSERT INTO tarifa (ruta_id, tipo_pasajero_id, precio_base, vigente_desde, vigente_hasta)
  SELECT r.id, tp.id, 0.00, '2025-01-01', NULL
  FROM ruta r JOIN tipo_pasajero tp ON tp.codigo = 'infante'
  WHERE @nueva;

-- 4. Documentos: la cédula o DNI de otro país, y el carné de extranjería de 9 a 12 caracteres
ALTER TABLE turista MODIFY tipo_documento ENUM('DNI','CE','PASAPORTE','CEDULA') NOT NULL;
ALTER TABLE turista DROP CONSTRAINT IF EXISTS ck_turista_documento;
ALTER TABLE turista ADD CONSTRAINT ck_turista_documento CHECK (
       (tipo_documento = 'DNI' AND numero_documento REGEXP '^[0-9]{8}$')
    OR (tipo_documento = 'CE' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{9,12}$')
    OR (tipo_documento = 'CEDULA' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{5,12}$')
    OR (tipo_documento = 'PASAPORTE' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{6,12}$'));
ALTER TABLE reserva_pasajero MODIFY tipo_documento ENUM('DNI','CE','PASAPORTE','CEDULA') NOT NULL;
ALTER TABLE reserva_pasajero DROP CONSTRAINT IF EXISTS ck_pasajero_documento;
ALTER TABLE reserva_pasajero ADD CONSTRAINT ck_pasajero_documento CHECK (
       (tipo_documento = 'DNI' AND numero_documento REGEXP '^[0-9]{8}$')
    OR (tipo_documento = 'CE' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{9,12}$')
    OR (tipo_documento = 'CEDULA' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{5,12}$')
    OR (tipo_documento = 'PASAPORTE' AND numero_documento COLLATE utf8mb4_bin REGEXP '^[A-Z0-9]{6,12}$'));

-- 5. Idiomas del turista: también francés y portugués
ALTER TABLE turista MODIFY idioma ENUM('es','en','fr','pt') NOT NULL DEFAULT 'es';
ALTER TABLE cliente MODIFY idioma ENUM('es','en','fr','pt') NOT NULL DEFAULT 'es';
ALTER TABLE resena MODIFY idioma ENUM('es','en','fr','pt') NOT NULL DEFAULT 'es';

-- 6. Pagos: transferencia bancaria y tarjeta o PayPal en línea
ALTER TABLE reserva MODIFY metodo_pago_elegido ENUM('yape','plin','muelle','transferencia','paypal') NOT NULL;
ALTER TABLE pago MODIFY metodo ENUM('yape','plin','efectivo_muelle','transferencia','pos','paypal') NOT NULL;
ALTER TABLE pago DROP CONSTRAINT IF EXISTS ck_pago_operacion;
ALTER TABLE pago ADD CONSTRAINT ck_pago_operacion CHECK (metodo NOT IN ('yape','plin','transferencia','paypal')
    OR numero_operacion IS NOT NULL);

-- 7. Alertas: el enlace al aviso oficial (SENAMHI o Capitanía)
ALTER TABLE alerta_lago ADD COLUMN IF NOT EXISTS enlace VARCHAR(300) NULL AFTER fuente;
ALTER TABLE alerta_lago DROP CONSTRAINT IF EXISTS ck_alerta_enlace;
ALTER TABLE alerta_lago ADD CONSTRAINT ck_alerta_enlace CHECK (enlace IS NULL OR enlace LIKE 'https://%');

-- 8. Productos: el WhatsApp de quien lo vende (si no lo pone, el turista escribe a la agencia)
ALTER TABLE producto ADD COLUMN IF NOT EXISTS whatsapp VARCHAR(16) NULL AFTER lugar;
ALTER TABLE producto DROP CONSTRAINT IF EXISTS ck_producto_whatsapp;
ALTER TABLE producto ADD CONSTRAINT ck_producto_whatsapp CHECK (whatsapp IS NULL
    OR whatsapp REGEXP '^(9[0-9]{8}|[+][0-9]{7,15})$');
