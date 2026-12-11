"""Cuentas de cliente (v2.14, tabla 22): el turista se registra, entra, ve sus reservas y
reserva con sus datos ya escritos.

No son cuentas del personal: no tienen rol, no entran al panel y su sesión va aparte
(session["cliente"] = "id.sello", ver seguridad.cliente_actual). Se reutiliza lo de las
cuentas del personal: la regla de la contraseña, bcrypt y el sello que hace que la sesión
deje de valer cuando la contraseña cambia (D-112).

Qué reservas son «suyas» (D-124): las que se hicieron con la cuenta abierta
(reserva.cliente_id) y, si el correo está confirmado, las que se hicieron antes con ese mismo
correo. Sin confirmar el correo no: cualquiera podría registrarse con el correo de otra persona.

Cada movimiento queda en la bitácora con usuario_id NULL (no es del personal), la tabla
'cliente' y su id, sin datos personales.
"""

import json

import bcrypt
import pymysql

from app import bd
from app.modelos import ERROR_DUPLICADO, ErrorNegocio, ErrorValidacion, bitacora, cuenta, exigir_rol
from app.modelos import validacion as v
from app.modelos.usuario import HASH_FICTICIO
from app.modelos.validacion import indice_duplicado
from app.servicios import paises, textos

YA_REGISTRADO = "Ya hay una cuenta con ese correo. Entra con tu contraseña o recupérala."
CLAVES_DISTINTAS = "Las dos contraseñas no son iguales."
CLAVE_INCORRECTA = "La contraseña no es correcta."


# --- Validación ---------------------------------------------------------------------------------

def normalizar_correo(correo):
    return str(correo or "").strip().lower()


def _correo(datos, errores):
    correo = normalizar_correo(datos.get("correo"))
    if not correo:
        errores["correo"] = "Escribe tu correo."
    elif len(correo) > 120 or not cuenta.PATRON_CORREO.match(correo):
        errores["correo"] = "Escribe un correo válido (por ejemplo, ana@gmail.com)."
    return correo


def _perfil(datos, errores):
    """Nombres, apellidos, celular, país e idioma (los datos que se ponen solos al reservar)."""
    pais = paises.codigo_de(str(datos.get("nacionalidad") or "").strip()) or None
    if pais and not paises.es_valido(pais):
        errores["nacionalidad"] = "Elige un país de la lista."
    return {
        "nombres": v.texto(datos, "nombres", errores, 2, 80, nombre="tus nombres"),
        "apellidos": v.texto(datos, "apellidos", errores, 2, 80, nombre="tus apellidos"),
        "telefono": v.telefono(datos, "telefono", errores),
        "nacionalidad": pais,
        "idioma": datos.get("idioma") if datos.get("idioma") in textos.IDIOMAS else "es",
    }


def _clave_nueva(datos, errores, campo="clave", repetir="repetir"):
    clave = datos.get(campo) or ""
    problema = cuenta.error_contrasena(clave)
    if problema:
        errores[campo] = problema
    elif clave != (datos.get(repetir) or ""):
        errores[repetir] = CLAVES_DISTINTAS
    return clave


def _anotar(cur, cliente_id, accion, ip, detalle=None):
    # Deja el movimiento en la bitácora: usuario_id NULL porque no es del personal.
    cur.execute(
        """
        INSERT INTO bitacora (usuario_id, accion, tabla_afectada, registro_id, detalle, ip)
        VALUES (NULL, %s, 'cliente', %s, %s, %s)
        """,
        (accion, cliente_id, json.dumps(detalle or {}), ip),
    )


# --- Registro, ingreso y sesión -----------------------------------------------------------------

def registrar(datos, ip):
    """Crea la cuenta y devuelve su id. Lanza ErrorValidacion con los errores por campo."""
    errores = {}
    correo = _correo(datos, errores)
    perfil = _perfil(datos, errores)
    clave = _clave_nueva(datos, errores)
    if not datos.get("acepta"):
        errores["acepta"] = "Para crear la cuenta, acepta la política de privacidad."
    if errores:
        raise ErrorValidacion(errores)
    try:
        with bd.transaccion() as cur:
            # Guarda la cuenta nueva con el hash de la contraseña (nunca la contraseña).
            cur.execute(
                """
                INSERT INTO cliente (correo, hash_contrasena, nombres, apellidos, telefono,
                                     nacionalidad, idioma)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (correo, cuenta.hash_de(clave), perfil["nombres"], perfil["apellidos"],
                 perfil["telefono"], perfil["nacionalidad"], perfil["idioma"]),
            )
            cliente_id = cur.lastrowid
            _anotar(cur, cliente_id, "cliente_registrado", ip, {"idioma": perfil["idioma"]})
    except pymysql.err.IntegrityError as error:
        if error.args[0] == ERROR_DUPLICADO and indice_duplicado(error) == "uk_cliente_correo":
            raise ErrorValidacion({"correo": YA_REGISTRADO}) from error
        raise
    return cliente_id


def buscar(cliente_id):
    """La cuenta con ese id (con su hash, para el sello de la sesión), o None."""
    # Devuelve la cuenta por su id (PRIMARY KEY), con su hash para el sello de la sesión.
    return bd.consultar_uno(
        """
        SELECT id, correo, hash_contrasena, nombres, apellidos, telefono, nacionalidad, idioma,
               correo_confirmado_en, activo, creado_en
        FROM cliente
        WHERE id = %s
        """,
        (cliente_id,),
    )


def buscar_por_correo(correo):
    # Devuelve la cuenta con ese correo (UNIQUE uk_cliente_correo), con su hash.
    return bd.consultar_uno(
        """
        SELECT id, correo, hash_contrasena, nombres, apellidos, telefono, nacionalidad, idioma,
               correo_confirmado_en, activo, creado_en
        FROM cliente
        WHERE correo = %s
        """,
        (normalizar_correo(correo),),
    )


def verificar(correo, clave):
    """La cuenta si el correo existe, está activa y la contraseña coincide; si no, None.

    Siempre se calcula un bcrypt (con un hash ficticio si no hay cuenta): así no se nota
    por el tiempo de respuesta si un correo tiene cuenta."""
    fila = buscar_por_correo(correo)
    datos = (clave or "").encode("utf-8")
    hash_guardado = fila["hash_contrasena"].encode("ascii") if fila else HASH_FICTICIO
    coincide = bcrypt.checkpw(datos[:cuenta.MAX_BYTES_BCRYPT], hash_guardado)
    if fila is None or len(datos) > cuenta.MAX_BYTES_BCRYPT or not coincide or not fila["activo"]:
        return None
    return fila


def valor_de_sesion(fila):
    """Lo que guarda la cookie: "id.sello" (el sello cambia si cambia la contraseña)."""
    return f"{fila['id']}.{cuenta.sello(fila['hash_contrasena'])}"


def registrar_ingreso(cliente_id, ip):
    with bd.transaccion() as cur:
        cur.execute("UPDATE cliente SET ultimo_acceso = NOW() WHERE id = %s", (cliente_id,))
        _anotar(cur, cliente_id, "cliente_ingreso", ip)


def anotar_sin_fallar(cliente_id, accion, ip, detalle=None):
    """Para lo que no puede fallar por la bitácora (salir, pedir un correo)."""
    try:
        with bd.transaccion() as cur:
            _anotar(cur, cliente_id, accion, ip, detalle)
    except pymysql.MySQLError:
        pass


# --- Mis datos, contraseña y borrar la cuenta ---------------------------------------------------

def actualizar_datos(cliente_id, datos, ip):
    errores = {}
    perfil = _perfil(datos, errores)
    if errores:
        raise ErrorValidacion(errores)
    with bd.transaccion() as cur:
        # Cambia los datos que se ponen solos al reservar (el correo no: con él se entra).
        cur.execute(
            """
            UPDATE cliente SET nombres = %s, apellidos = %s, telefono = %s, nacionalidad = %s,
                               idioma = %s
            WHERE id = %s
            """,
            (perfil["nombres"], perfil["apellidos"], perfil["telefono"], perfil["nacionalidad"],
             perfil["idioma"], cliente_id),
        )
        _anotar(cur, cliente_id, "cliente_datos", ip)
    return perfil


def cambiar_contrasena(cliente_id, datos, ip):
    """Con la contraseña actual. Devuelve la cuenta ya cambiada (para renovar la sesión)."""
    errores = {}
    fila = buscar(cliente_id)
    if fila is None or not cuenta.coincide(datos.get("actual"), fila["hash_contrasena"]):
        errores["actual"] = CLAVE_INCORRECTA
    _clave_nueva(datos, errores, "nueva", "repetir")
    if errores:
        raise ErrorValidacion(errores)
    return _poner_contrasena(cliente_id, datos["nueva"], "cliente_contrasena_cambiada", ip)


def restablecer(cliente_id, datos, ip):
    """Desde el enlace del correo (la ruta ya revisó que el enlace es válido)."""
    errores = {}
    _clave_nueva(datos, errores, "nueva", "repetir")
    if errores:
        raise ErrorValidacion(errores)
    return _poner_contrasena(cliente_id, datos["nueva"], "cliente_contrasena_restablecida", ip)


def _poner_contrasena(cliente_id, clave, accion, ip):
    with bd.transaccion() as cur:
        # El hash nuevo: el sello cambia y las otras sesiones de la cuenta dejan de valer.
        cur.execute("UPDATE cliente SET hash_contrasena = %s WHERE id = %s",
                    (cuenta.hash_de(clave), cliente_id))
        _anotar(cur, cliente_id, accion, ip)
    return buscar(cliente_id)


def eliminar(cliente_id, clave, ip):
    """Borra la cuenta (derecho de cancelación, Ley 29733). Sus reservas quedan, sin la cuenta
    (fk_reserva_cliente: ON DELETE SET NULL): la agencia las necesita para el viaje."""
    fila = buscar(cliente_id)
    if fila is None or not cuenta.coincide(clave, fila["hash_contrasena"]):
        raise ErrorValidacion({"clave": CLAVE_INCORRECTA})
    with bd.transaccion() as cur:
        _anotar(cur, cliente_id, "cliente_eliminado", ip)
        cur.execute("DELETE FROM cliente WHERE id = %s", (cliente_id,))


def confirmar_correo(cliente_id, correo):
    """Marca el correo como confirmado si el enlace es de la cuenta y del correo de ahora.
    Devuelve True si quedó confirmado (o ya lo estaba)."""
    with bd.transaccion() as cur:
        # Solo si el correo del enlace sigue siendo el de la cuenta.
        cur.execute("SELECT correo_confirmado_en FROM cliente WHERE id = %s AND correo = %s "
                    "FOR UPDATE", (cliente_id, normalizar_correo(correo)))
        fila = cur.fetchone()
        if fila is None:
            return False
        if fila["correo_confirmado_en"] is None:
            cur.execute("UPDATE cliente SET correo_confirmado_en = NOW() WHERE id = %s",
                        (cliente_id,))
            _anotar(cur, cliente_id, "cliente_correo_confirmado", None)
    return True


# --- Sus reservas -------------------------------------------------------------------------------

def reservas(cliente):
    """Las reservas de la cuenta: las hechas con ella y, con el correo confirmado, las hechas
    antes con ese correo. De la salida más nueva a la más antigua."""
    confirmado = cliente["correo_confirmado_en"] is not None
    # Dos partes unidas: por la cuenta (ix_reserva_cliente) y por el correo del titular
    # (ix_turista_correo), así cada una usa su índice. UNION quita las repetidas.
    return bd.consultar(
        """
        SELECT x.codigo, x.estado, x.total, x.creada_en, x.vigente, s.fecha_hora_zarpe,
               ru.nombre AS ruta_nombre,
               (SELECT COUNT(*) FROM reserva_pasajero rp WHERE rp.reserva_id = x.id) AS pasajeros
        FROM (
            SELECT r.id, r.codigo, r.estado, r.total, r.creada_en, r.salida_id,
                   (r.estado <> 'pendiente_pago' OR r.vence_en > NOW()) AS vigente
            FROM reserva r
            WHERE r.cliente_id = %s
            UNION
            SELECT r.id, r.codigo, r.estado, r.total, r.creada_en, r.salida_id,
                   (r.estado <> 'pendiente_pago' OR r.vence_en > NOW()) AS vigente
            FROM turista t
            JOIN reserva r ON r.turista_id = t.id
            WHERE %s AND t.correo = %s
        ) x
        JOIN salida s ON s.id = x.salida_id
        JOIN ruta ru ON ru.id = s.ruta_id
        ORDER BY s.fecha_hora_zarpe DESC
        LIMIT 50
        """,
        (cliente["id"], confirmado, cliente["correo"]),
    )


def es_suya(cliente, codigo):
    """¿La reserva con ese código es de la cuenta? (para abrirla sin pedir el documento)."""
    confirmado = cliente["correo_confirmado_en"] is not None
    # Busca la reserva por su código (uk_reserva_codigo) y revisa si es de la cuenta.
    return bd.consultar_uno(
        """
        SELECT 1 AS si
        FROM reserva r
        JOIN turista t ON t.id = r.turista_id
        WHERE r.codigo = %s AND (r.cliente_id = %s OR (%s AND t.correo = %s))
        """,
        (codigo, cliente["id"], confirmado, cliente["correo"]),
    ) is not None


def vincular_reserva(cliente_id, codigo):
    """La reserva recién hecha con la cuenta abierta queda en «Mis reservas»."""
    with bd.transaccion() as cur:
        # Solo si todavía no es de otra cuenta.
        cur.execute("UPDATE reserva SET cliente_id = %s WHERE codigo = %s AND cliente_id IS NULL",
                    (cliente_id, codigo))


# --- Para el administrador (v2.15) --------------------------------------------------------------

def listar_para_admin(actor):
    """Las cuentas de cliente para el administrador: contacto, si confirmó el correo, cuántas
    reservas hizo con la cuenta y si está activa. Nunca la contraseña (ni su hash)."""
    exigir_rol(actor, "admin")
    # Devuelve cada cuenta con cuántas reservas se hicieron con ella, de la más nueva a la más
    # antigua.
    return bd.consultar(
        """
        SELECT c.id, c.correo, c.nombres, c.apellidos, c.telefono, c.nacionalidad, c.idioma,
               c.correo_confirmado_en, c.activo, c.ultimo_acceso, c.creado_en,
               (SELECT COUNT(*) FROM reserva r WHERE r.cliente_id = c.id) AS reservas
        FROM cliente c
        ORDER BY c.creado_en DESC, c.id DESC
        """
    )


def cambiar_activo(actor, cliente_id, activo, ip):
    """Activa o desactiva una cuenta de cliente con un clic (como D-114 con el personal).

    Desactivada, no puede entrar y pierde la sesión en su siguiente clic (cliente_actual revisa
    `activo`). Sus reservas siguen en pie: el viaje no depende de la cuenta. Devuelve el correo.
    """
    exigir_rol(actor, "admin")
    activo = 1 if activo else 0
    with bd.transaccion() as cur:
        # Devuelve la cuenta y la BLOQUEA hasta el COMMIT.
        cur.execute("SELECT correo, activo FROM cliente WHERE id = %s FOR UPDATE", (cliente_id,))
        fila = cur.fetchone()
        if fila is None:
            raise ErrorNegocio("Esa cuenta ya no existe.")
        if fila["activo"] != activo:
            cur.execute("UPDATE cliente SET activo = %s WHERE id = %s", (activo, cliente_id))
            bitacora.anotar(cur, actor.id, "cliente_activado" if activo else "cliente_desactivado",
                            "cliente", cliente_id, {}, ip)
    return fila["correo"]
