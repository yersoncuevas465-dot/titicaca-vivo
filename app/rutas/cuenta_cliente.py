"""Cuenta de cliente (v2.14, D-124): crear la cuenta, entrar y salir, «Mi cuenta» (mis reservas
y mis datos), cambiar o recuperar la contraseña, confirmar el correo y borrar la cuenta.

Ningún SQL aquí: todo está en modelos/cliente.py. La sesión va aparte de la del personal
(seguridad.cliente_actual): una cuenta de cliente nunca llega al panel. Estas páginas muestran
datos personales: el navegador no las guarda y el service worker no las copia (/cuenta va solo
por la red).

Los enlaces de los correos van firmados con la SECRET_KEY (itsdangerous, que ya viene con
Flask): el de confirmar el correo vence a las 48 horas y el de cambiar la contraseña a los 30
minutos y sirve una sola vez (lleva el sello de la contraseña: al cambiarla, deja de valer).
Con el correo simulado y fuera de producción, el enlace se muestra en la página (demostración).
"""

import hmac

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.formularios import poner_errores
from app.formularios.cliente import (
    FormularioBorrarCuenta,
    FormularioCambiarClave,
    FormularioCrearCuenta,
    FormularioEntrarCliente,
    FormularioMisDatos,
    FormularioNuevaClave,
    FormularioOlvide,
)
from app.modelos import ErrorValidacion, cuenta
from app.modelos import cliente as modelo_cliente
from app.seguridad import (
    abrir_sesion_cliente,
    cerrar_sesion_cliente,
    cliente_actual,
    destino_seguro,
    ip_cliente,
    limitador,
    requiere_cliente,
)
from app.servicios import correo, paises, textos
from app.servicios.textos import t, traducir_formulario

bp = Blueprint("cuenta", __name__, url_prefix="/cuenta")

MAL_INGRESO = "Correo o contraseña incorrectos."
ENLACE_INVALIDO = "El enlace no es válido o ya venció. Pide otro."


@bp.before_request
def sin_cache():
    g.sin_cache = True                 # datos personales: el navegador no guarda estas páginas


def _volver(por_defecto="cuenta.inicio"):
    return destino_seguro(request.args.get("next")) or url_for(por_defecto)


# --- Correos con enlace firmado ------------------------------------------------------------------

def _firmador(uso):
    return URLSafeTimedSerializer(current_app.secret_key, salt=f"cliente-{uso}")


def _modo_demostracion():
    config = current_app.config
    return config["CORREO_SIMULAR"] and config["ENTORNO"] != "produccion"


def _mandar(fila, asunto, cuerpo, enlace):
    """Manda el correo en el idioma de la cuenta. En la demostración, el enlace queda en la
    sesión para mostrarlo en la página (el correo simulado no sale a internet)."""
    correo.enviar(fila["correo"], asunto, cuerpo)
    if _modo_demostracion():
        session["enlace_demo"] = enlace


def _correo_confirmar(fila):
    token = _firmador("confirmar").dumps({"id": fila["id"], "correo": fila["correo"]})
    enlace = url_for("cuenta.confirmar", token=token, _external=True)
    if fila["idioma"] == "en":
        asunto = "Titicaca Vivo: confirm your email"
        cuerpo = (f"Hi {fila['nombres']}:\n\nTo confirm your email, open this link (valid for 48 "
                  f"hours):\n{enlace}\n\nWith your email confirmed, your account also shows the "
                  "bookings you made before with this email.\n\nIf you did not create an account "
                  "on Titicaca Vivo, just ignore this message.")
    else:
        asunto = "Titicaca Vivo: confirma tu correo"
        cuerpo = (f"Hola, {fila['nombres']}:\n\nPara confirmar tu correo abre este enlace (vale 48 "
                  f"horas):\n{enlace}\n\nCon el correo confirmado, en tu cuenta verás también las "
                  "reservas que hiciste antes con este correo.\n\nSi no creaste una cuenta en "
                  "Titicaca Vivo, no hagas nada.")
    _mandar(fila, asunto, cuerpo, enlace)


def _correo_clave(fila):
    datos = {"id": fila["id"], "sello": cuenta.sello(fila["hash_contrasena"])}
    enlace = url_for("cuenta.restablecer", token=_firmador("clave").dumps(datos), _external=True)
    if fila["idioma"] == "en":
        asunto = "Titicaca Vivo: change your password"
        cuerpo = (f"Hi {fila['nombres']}:\n\nTo choose a new password, open this link (valid for "
                  f"30 minutes and only once):\n{enlace}\n\nIf you did not ask for it, ignore this "
                  "message: your password stays the same.")
    else:
        asunto = "Titicaca Vivo: cambia tu contraseña"
        cuerpo = (f"Hola, {fila['nombres']}:\n\nPara elegir una contraseña nueva abre este enlace "
                  f"(vale 30 minutos y una sola vez):\n{enlace}\n\nSi no lo pediste, no hagas "
                  "nada: tu contraseña sigue igual.")
    _mandar(fila, asunto, cuerpo, enlace)


# --- Crear la cuenta, entrar y salir ------------------------------------------------------------

@bp.route("/crear", methods=["GET", "POST"])
@limitador.limit(lambda: current_app.config["LIMITE_REGISTRO_CLIENTE"], methods=["POST"])
def crear():
    if cliente_actual():
        return redirect(url_for("cuenta.inicio"))
    f = FormularioCrearCuenta()
    codigo = 200
    if f.is_submitted():
        if f.sitio_web.data:                       # la trampa para robots vino llena
            return redirect(url_for("publico.inicio"), code=303)
        if not f.validate():
            codigo = 422
        else:
            datos = {c: f[c].data for c in ("nombres", "apellidos", "telefono", "nacionalidad",
                                            "correo", "clave", "repetir", "acepta")}
            datos["idioma"] = textos.idioma()
            try:
                cliente_id = modelo_cliente.registrar(datos, ip_cliente())
            except ErrorValidacion as error:
                poner_errores(f, error.errores)
                codigo = 422
            else:
                fila = modelo_cliente.buscar(cliente_id)
                abrir_sesion_cliente(fila)
                _correo_confirmar(fila)
                flash(t("Tu cuenta quedó creada, {nombre}. Te mandamos un correo para confirmarlo.",
                        nombre=fila["nombres"]), "exito")
                return redirect(_volver(), code=303)
    traducir_formulario(f)
    return render_template("cuenta/crear.html", f=f, paises=paises.opciones(),
                           efimera=current_app.config["BASE_EFIMERA"]), codigo


def _ingreso_fallido(respuesta):
    return respuesta.status_code == 401            # solo cuentan los intentos equivocados


@bp.route("/entrar", methods=["GET", "POST"])
@limitador.limit(lambda: current_app.config["LIMITE_INTENTOS_CLIENTE"], methods=["POST"],
                 deduct_when=_ingreso_fallido)
def entrar():
    if cliente_actual():
        return redirect(_volver())
    f = FormularioEntrarCliente()
    codigo, error_general = 200, None
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            fila = modelo_cliente.verificar(f.correo.data, f.clave.data)
            if fila is None:
                error_general, codigo = t(MAL_INGRESO), 401      # nunca qué parte falló
            else:
                abrir_sesion_cliente(fila)
                modelo_cliente.registrar_ingreso(fila["id"], ip_cliente())
                return redirect(_volver(), code=303)
    traducir_formulario(f)
    return render_template("cuenta/entrar.html", f=f, error_general=error_general,
                           enlace_demo=session.pop("enlace_demo", None)), codigo


@bp.route("/salir", methods=["POST"])
def salir():
    actual = cliente_actual()
    cerrar_sesion_cliente()
    if actual:
        modelo_cliente.anotar_sin_fallar(actual["id"], "cliente_salida", ip_cliente())
    flash(t("Cerraste tu sesión."), "info")
    return redirect(url_for("publico.inicio"), code=303)


# --- Mi cuenta: mis reservas y mis datos ---------------------------------------------------------

@bp.route("")
@requiere_cliente
def inicio():
    c = cliente_actual()
    return render_template("cuenta/inicio.html", c=c, reservas=modelo_cliente.reservas(c),
                           pais=paises.nombre(c["nacionalidad"]) if c["nacionalidad"] else None,
                           enlace_demo=session.pop("enlace_demo", None))


@bp.route("/confirmacion", methods=["POST"])
@limitador.limit(lambda: current_app.config["LIMITE_CORREOS_CLIENTE"])
@requiere_cliente
def reenviar_confirmacion():
    c = cliente_actual()
    if c["correo_confirmado_en"] is None:
        _correo_confirmar(modelo_cliente.buscar(c["id"]))
        flash(t("Te mandamos otra vez el enlace para confirmar tu correo."), "info")
    return redirect(url_for("cuenta.inicio"), code=303)


@bp.route("/confirmar/<token>")
def confirmar(token):
    horas = current_app.config["HORAS_ENLACE_CONFIRMAR"]
    try:
        datos = _firmador("confirmar").loads(token, max_age=horas * 3600)
    except SignatureExpired:
        flash(t("El enlace venció. Pide otro desde tu cuenta."), "error")
        return redirect(url_for("cuenta.inicio"))
    except BadSignature:
        abort(404)
    if modelo_cliente.confirmar_correo(datos.get("id"), datos.get("correo")):
        flash(t("¡Listo! Tu correo quedó confirmado."), "exito")
    else:
        flash(t(ENLACE_INVALIDO), "error")
    return redirect(url_for("cuenta.inicio"))


@bp.route("/datos", methods=["GET", "POST"])
@requiere_cliente
def datos():
    c = cliente_actual()
    f = FormularioMisDatos(data=None if request.method == "POST" else {
        **c, "nacionalidad": paises.nombre(c["nacionalidad"]) if c["nacionalidad"] else ""})
    codigo = 200
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            try:
                perfil = modelo_cliente.actualizar_datos(
                    c["id"], {k: f[k].data for k in ("nombres", "apellidos", "telefono",
                                                     "nacionalidad", "idioma")}, ip_cliente())
            except ErrorValidacion as error:
                poner_errores(f, error.errores)
                codigo = 422
            else:
                session["idioma"] = perfil["idioma"]
                flash(t("Guardamos tus datos."), "exito")
                return redirect(url_for("cuenta.inicio"), code=303)
    traducir_formulario(f)
    return render_template("cuenta/datos.html", f=f, paises=paises.opciones()), codigo


# --- Contraseña: cambiarla, recuperarla y borrar la cuenta ------------------------------------

@bp.route("/contrasena", methods=["GET", "POST"])
@requiere_cliente
def contrasena():
    c = cliente_actual()
    f = FormularioCambiarClave()
    codigo = 200
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            try:
                nueva = modelo_cliente.cambiar_contrasena(
                    c["id"], {k: f[k].data for k in ("actual", "nueva", "repetir")}, ip_cliente())
            except ErrorValidacion as error:
                poner_errores(f, error.errores)
                codigo = 422
            else:
                abrir_sesion_cliente(nueva)          # esta sesión sigue; las demás se cierran
                flash(t("Cambiaste tu contraseña."), "exito")
                return redirect(url_for("cuenta.inicio"), code=303)
    traducir_formulario(f)
    return render_template("cuenta/contrasena.html", f=f), codigo


@bp.route("/olvide", methods=["GET", "POST"])
@limitador.limit(lambda: current_app.config["LIMITE_CORREOS_CLIENTE"], methods=["POST"])
def olvide():
    f = FormularioOlvide()
    codigo = 200
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            fila = modelo_cliente.buscar_por_correo(f.correo.data)
            if fila and fila["activo"]:
                _correo_clave(fila)
                modelo_cliente.anotar_sin_fallar(fila["id"], "cliente_pidio_clave", ip_cliente())
            # El mismo mensaje exista o no la cuenta: así nadie averigua qué correos tienen cuenta.
            flash(t("Si hay una cuenta con ese correo, te mandamos un enlace para elegir una "
                    "contraseña nueva. Revisa también la carpeta de spam."), "info")
            return redirect(url_for("cuenta.entrar"), code=303)
    traducir_formulario(f)
    return render_template("cuenta/olvide.html", f=f), codigo


@bp.route("/restablecer/<token>", methods=["GET", "POST"])
def restablecer(token):
    minutos = current_app.config["MINUTOS_ENLACE_CLAVE"]
    try:
        datos = _firmador("clave").loads(token, max_age=minutos * 60)
    except BadSignature:                               # también si venció (SignatureExpired)
        datos = None
    fila = modelo_cliente.buscar(datos.get("id")) if datos else None
    sello = str(datos.get("sello")) if datos else ""
    if (fila is None or not fila["activo"]
            or not hmac.compare_digest(cuenta.sello(fila["hash_contrasena"]), sello)):
        flash(t(ENLACE_INVALIDO), "error")
        return redirect(url_for("cuenta.olvide"))
    f = FormularioNuevaClave()
    codigo = 200
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            try:
                nueva = modelo_cliente.restablecer(
                    fila["id"], {k: f[k].data for k in ("nueva", "repetir")}, ip_cliente())
            except ErrorValidacion as error:
                poner_errores(f, error.errores)
                codigo = 422
            else:
                abrir_sesion_cliente(nueva)
                flash(t("Listo: ya tienes tu contraseña nueva."), "exito")
                return redirect(url_for("cuenta.inicio"), code=303)
    traducir_formulario(f)
    return render_template("cuenta/restablecer.html", f=f), codigo


@bp.route("/borrar", methods=["GET", "POST"])
@requiere_cliente
def borrar():
    c = cliente_actual()
    f = FormularioBorrarCuenta()
    codigo = 200
    if f.is_submitted():
        if not f.validate():
            codigo = 422
        else:
            try:
                modelo_cliente.eliminar(c["id"], f.clave.data, ip_cliente())
            except ErrorValidacion as error:
                poner_errores(f, error.errores)
                codigo = 422
            else:
                cerrar_sesion_cliente()
                flash(t("Borramos tu cuenta. Tus reservas siguen en pie: las ves con su código en "
                        "«Mi reserva»."), "info")
                return redirect(url_for("publico.inicio"), code=303)
    traducir_formulario(f)
    return render_template("cuenta/borrar.html", f=f), codigo
