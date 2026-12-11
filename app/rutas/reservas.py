"""Reservar, ver la reserva, "Mi reserva", boleto con QR y reporte de pago (F4, nivel Oro).
F6: reprogramar o pedir la devolución si la salida se suspende (RN-11) y dejar una reseña
(RN-13). Todo en español o en inglés (servicios/textos.py).

Todo POST lleva CSRF y sigue el patrón POST → redirect (303) → GET.
"""

import re

from flask import (
    Blueprint,
    Response,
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
from flask_login import current_user

from app.formularios.reserva import (
    SIN_ELEGIR,
    FormularioMiReserva,
    FormularioOlvideCodigo,
    FormularioPago,
    FormularioPasajero,
    FormularioReprogramar,
    FormularioResena,
    FormularioReserva,
)
from app.modelos import ErrorNegocio, ErrorValidacion, salida, tarifa
from app.modelos import cliente as modelo_cliente
from app.modelos import pago as modelo_pago
from app.modelos import reprogramacion as modelo_reprogramacion
from app.modelos import resena as modelo_resena
from app.modelos import reserva as modelo_reserva
from app.seguridad import cliente_actual, ip_cliente, limitador
from app.servicios import (
    avisos,
    formato,
    paises,
    paypal,
    pdf,
    qr,
    reniec,
    textos,
    tipo_cambio,
    whatsapp,
    whatsapp_api,
)
from app.servicios.textos import mensaje, t, texto_plano, traducir_formulario

bp = Blueprint("reservas", __name__)

ESTADOS_CON_BOLETO = ("confirmada", "pagada", "abordada")
# El operador vende con este mismo formulario a quien llega al muelle o escribe por WhatsApp.
CANALES_DEL_OPERADOR = {"mostrador": "Muelle u oficina", "whatsapp": "WhatsApp"}


@bp.before_request
def sin_cache():
    # Estas páginas muestran datos personales: el navegador no debe guardarlas.
    g.sin_cache = True


# --- Acceso a una reserva (código + documento del titular) -----------------------------------

def _tiene_acceso(codigo):
    if codigo in session.get("reservas_validadas", []):
        return True
    # v2.14: con la cuenta de cliente abierta, sus reservas se abren sin pedir el documento
    cliente = cliente_actual()
    return cliente is not None and modelo_cliente.es_suya(cliente, codigo)


def _es_de_oficina():
    """Operador o admin con sesión: ven el boleto de cualquier reserva (para mandarlo o
    imprimirlo). Las acciones del turista (pagar, reprogramar, reseña) siguen siendo suyas."""
    return current_user.is_authenticated and current_user.rol in ("operador", "admin")


def _vende_el_operador():
    return current_user.is_authenticated and current_user.rol == "operador"


def _dar_acceso(codigo):
    lista = [c for c in session.get("reservas_validadas", []) if c != codigo] + [codigo]
    session["reservas_validadas"] = lista[-10:]


def _reserva_o_404(codigo):
    codigo = modelo_reserva.normalizar_codigo(codigo)
    if not modelo_reserva.PATRON_CODIGO.match(codigo):
        abort(404)
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None:
        abort(404)
    return datos


def _pedir_acceso(datos):
    """Sin identificarse, las acciones de la reserva llevan a "Mi reserva"."""
    return redirect(url_for("reservas.mi_reserva", codigo=datos["codigo"]))


# --- Reservar --------------------------------------------------------------------------------

def metodos_de_pago():
    """v2.21 (observación de cinco compañeros): todas las formas de pagar que la agencia tiene
    listas. La tarjeta o PayPal (cualquier país, se verifica solo) y la transferencia aparecen
    solo si están configuradas."""
    opciones = [("yape", "Yape"), ("plin", "Plin")]
    if paypal.disponible():
        opciones.append(("paypal", "Tarjeta de crédito o débito, o PayPal: en línea, desde "
                                   "cualquier país"))
    if current_app.config["BANCO_DATOS"]:
        opciones.append(("transferencia", "Transferencia o depósito bancario"))
    opciones.append(("muelle", "En el muelle, antes de subir (efectivo o tarjeta)"))
    return opciones


def _poner_errores(formulario, errores):
    """Pone cada error del modelo junto a su campo. Devuelve los que no tienen campo."""
    sueltos = []
    for nombre, texto in errores.items():
        texto = mensaje(texto)
        campo = None
        if nombre.startswith("acompanantes-"):
            _, indice, subcampo = nombre.split("-", 2)
            if int(indice) < len(formulario.acompanantes.entries):
                campo = formulario.acompanantes.entries[int(indice)].form[subcampo]
        elif nombre in formulario:
            campo = formulario[nombre]
        if campo is None:
            sueltos.append(texto)
        else:
            campo.errors = [*campo.errors, texto]
    return sueltos


def _solicitud(formulario, salida_id):
    def persona(nombres, apellidos, tipo, numero, pais, tipo_pasajero):
        return modelo_reserva.Persona(nombres, apellidos, tipo, numero, pais, tipo_pasajero or None)

    f = formulario
    return modelo_reserva.Solicitud(
        salida_id=salida_id,
        titular=persona(f.titular_nombres.data, f.titular_apellidos.data,
                        f.titular_tipo_documento.data, f.titular_numero_documento.data,
                        f.titular_nacionalidad.data, f.titular_tipo_pasajero_id.data),
        telefono=f.telefono.data,
        correo=f.correo.data,
        titular_viaja=f.titular_viaja.data,
        metodo_pago=f.metodo_pago.data,
        acompanantes=[persona(a.nombres.data, a.apellidos.data, a.tipo_documento.data,
                              a.numero_documento.data, a.nacionalidad.data, a.tipo_pasajero_id.data)
                      for a in (e.form for e in f.acompanantes.entries)],
        idioma=textos.idioma(),
    )


@bp.route("/salidas/<int:salida_id>/reservar", methods=["GET", "POST"])
def reservar(salida_id):
    datos_salida = salida.buscar_publica(salida_id)
    if datos_salida is None:
        abort(404)
    reservable = datos_salida["estado_publico"] in ("disponible", "pocos_cupos")
    precios = tarifa.precios_para_salida(salida_id)
    # v2.21: el tipo en el idioma de la página (observación de un compañero) y «Gratis» para el
    # menor de 3 años
    opciones = [SIN_ELEGIR] + [
        (p["tipo_pasajero_id"], f"{t(p['nombre'])} · {formato.precio(p['precio'])}")
        for p in precios]
    maximo = current_app.config["MAX_PASAJEROS_POR_RESERVA"]

    formulario = FormularioReserva()
    formulario.metodo_pago.choices = metodos_de_pago()
    cliente = None if _vende_el_operador() else cliente_actual()
    if request.method == "GET":
        formulario.token_envio.data = modelo_reserva.generar_token()
        if cliente:                          # v2.14: con la cuenta abierta, sus datos ya escritos
            formulario.titular_nombres.data = cliente["nombres"]
            formulario.titular_apellidos.data = cliente["apellidos"]
            formulario.correo.data = cliente["correo"]
            formulario.telefono.data = cliente["telefono"]
            if cliente["nacionalidad"]:
                formulario.titular_nacionalidad.data = paises.nombre(cliente["nacionalidad"])
        cantidad = min(max(request.args.get("acompanantes", 0, type=int), 0), maximo - 1)
        for _ in range(cantidad):
            formulario.acompanantes.append_entry()
    formulario.titular_tipo_pasajero_id.choices = opciones
    for entrada in formulario.acompanantes.entries:
        entrada.form.tipo_pasajero_id.choices = opciones
    plantilla = FormularioPasajero(prefix="acompanantes-__I__-")
    plantilla.tipo_pasajero_id.choices = opciones

    codigo_http = 200 if reservable else 409
    errores_sueltos = []
    venta = _vende_el_operador()
    canal = request.form.get("canal")
    canal = canal if canal in CANALES_DEL_OPERADOR else "mostrador"     # lista blanca
    if request.method == "POST":
        if not reservable:
            errores_sueltos.append(t("Esta salida ya no recibe reservas."))
        elif not formulario.validate():
            codigo_http = 422
        else:
            solicitud = _solicitud(formulario, salida_id)
            if venta:
                solicitud.canal = canal
            try:
                codigo, nueva = modelo_reserva.crear(
                    solicitud, formulario.token_envio.data, ip=ip_cliente(),
                    usuario_id=current_user.id if venta else None)   # la venta queda a su nombre
            except ErrorValidacion as error:
                errores_sueltos = _poner_errores(formulario, error.errores)
                codigo_http = 422
            except ErrorNegocio as error:
                if error.campo and error.campo in formulario:
                    _poner_errores(formulario, {error.campo: error.mensaje})
                else:
                    errores_sueltos.append(mensaje(error.mensaje))
                codigo_http = 422
            else:
                if nueva:                    # v2.16: el titular recibe su reserva por correo
                    avisos.reserva_registrada(codigo)
                if venta:                    # el operador sigue en el panel, en la ficha
                    if nueva:
                        flash(f"Listo: la reserva {codigo} quedó registrada "
                              f"({CANALES_DEL_OPERADOR[canal]}). Mándale la confirmación por "
                              "WhatsApp.", "exito")
                    else:
                        flash(f"La reserva {codigo} ya estaba registrada: no se creó otra.", "info")
                    return redirect(url_for("panel.reserva_detalle", codigo=codigo), code=303)
                _dar_acceso(codigo)
                if cliente:                  # v2.14: queda en «Mis reservas» de su cuenta
                    modelo_cliente.vincular_reserva(cliente["id"], codigo)
                if nueva:
                    flash(t("¡Listo! Tu reserva {codigo} quedó registrada.", codigo=codigo),
                          "exito")
                else:
                    flash(t("Tu reserva {codigo} ya estaba registrada: no se creó otra.",
                            codigo=codigo), "info")
                return redirect(url_for("reservas.ver", codigo=codigo), code=303)

    traducir_formulario(formulario)
    traducir_formulario(plantilla)
    return render_template(
        "reservas/reservar.html", s=datos_salida, f=formulario, plantilla=plantilla,
        precios=precios, reservable=reservable, errores_sueltos=errores_sueltos,
        paises=paises.opciones(), maximo=maximo,
        minutos_pago=current_app.config["MINUTOS_VENCIMIENTO_PAGO"], en_linea=paypal.disponible(),
        venta=venta, canales=CANALES_DEL_OPERADOR, canal=canal,
        consulta_dni=reniec.disponible(), cambio=tipo_cambio.del_dia(),     # APIs (v2.2)
        alertas=salida.alertas_que_la_afectan(salida_id) if reservable else [],   # v2.21
    ), codigo_http


# --- Ver la reserva y "Mi reserva" ---------------------------------------------------------------

@bp.route("/reservas/<codigo>")
def ver(codigo):
    datos = _reserva_o_404(codigo)
    para_resena = modelo_resena.para_la_reserva(datos["codigo"])
    en_linea = _se_puede_pagar_en_linea(datos)
    if en_linea and paypal.modo() != "simulado":
        g.formularios_hacia = paypal.DOMINIOS      # el botón de pago termina en PayPal
    return render_template(
        "reservas/reserva.html", r=datos, acceso=_tiene_acceso(datos["codigo"]),
        pasajeros=modelo_reserva.pasajeros(datos["id"]),
        pagos=modelo_reserva.pagos(datos["id"]),
        hospedajes=modelo_reserva.hospedajes(datos["id"]),
        con_boleto=datos["estado"] in ESTADOS_CON_BOLETO,
        puede_reprogramar=modelo_reprogramacion.puede(datos),
        # v2.21: hasta cuándo puede pedir la devolución y, si ya la pidió, hasta cuándo se la dan
        plazo_devolucion=modelo_reprogramacion.plazo_para_pedir(datos["fecha_hora_zarpe"]),
        dias_devolver=current_app.config["DIAS_DEVOLVER"],
        devolucion=(modelo_reprogramacion.devolucion_de(datos["id"])
                    if datos["estado"] == "cancelada" else None),
        puede_resenar=modelo_resena.por_que_no(para_resena) is None,
        enlace_whatsapp=_whatsapp_del_turista(datos),
        puede_mandar_correo=_se_puede_mandar_por_correo(datos),
        # v2.21: el servidor se la manda a su WhatsApp (si dejó celular y la agencia lo tiene listo)
        puede_mandar_whatsapp=_se_puede_mandar_por_whatsapp(datos),
        # v2.21: pagar con tarjeta o PayPal (cuánto en dólares, con el cambio de SUNAT)
        en_linea=en_linea, dolares=(paypal.en_dolares(_saldo(datos), tipo_cambio.del_dia())[0]
                                    if en_linea else None),
    )


def _saldo(datos):
    return max(datos["total"] - datos["pagado"] - datos["reportado"], 0)


def _se_puede_pagar_en_linea(datos):
    return (paypal.disponible() and datos["estado"] == "pendiente_pago" and bool(datos["vigente"])
            and _saldo(datos) > 0)


# --- v2.21: pagar con tarjeta o PayPal (observación de cinco compañeros) ----------------------

@bp.route("/reservas/<codigo>/paypal", methods=["POST"])
def paypal_pagar(codigo):
    """Crea la orden en PayPal por lo que falta pagar y lleva al turista a pagarla. El lugar se
    guarda 30 minutos más mientras paga."""
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    if not _se_puede_pagar_en_linea(datos):
        flash(t("Esta reserva no está esperando un pago."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    try:
        _, destino, _, _ = paypal.crear_orden(datos["codigo"], _saldo(datos), tipo_cambio.del_dia())
    except paypal.PagoNoDisponible as error:
        current_app.logger.error("PayPal no creó la orden de %s: %s", datos["codigo"], error)
        flash(t("El pago en línea no responde ahora. Inténtalo en unos minutos o elige otro "
                "medio."), "error")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    modelo_reserva.guardar_lugar_mientras_paga(datos["codigo"])
    return redirect(destino, code=303)


@bp.route("/reservas/<codigo>/paypal/volver")
def paypal_volver(codigo):
    """PayPal trae de vuelta al turista con su orden (?token=). Aquí se cobra y se revisa que sea
    de esta reserva y por su monto. No pide el documento: quien llega aquí ya pagó en PayPal, y la
    orden dice de qué reserva es (lo puso el servidor). Si la reserva ya no se podía pagar, se le
    devuelve el dinero."""
    datos = _reserva_o_404(codigo)
    orden = request.args.get("token", "")
    if not re.fullmatch(r"[A-Z0-9]{8,40}", orden):
        abort(400)
    ver_reserva = redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    try:
        cobro = paypal.capturar(orden)
    except paypal.PagoNoDisponible as error:
        current_app.logger.error("PayPal no confirmó la orden de %s: %s", datos["codigo"], error)
        flash(t("No pudimos confirmar tu pago con PayPal. Si se te cobró, escríbenos con tu código "
                "y lo revisamos."), "error")
        return ver_reserva
    if cobro["estado"] != "COMPLETED" or cobro["codigo"] != datos["codigo"]:
        flash(t("El pago no se completó. Puedes intentarlo otra vez o elegir otro medio."), "error")
        return ver_reserva
    try:
        resultado = modelo_pago.registrar_pago_en_linea(
            datos["codigo"], cobro["captura"], cobro["soles"],
            f"Pagado en línea con PayPal: US$ {cobro['dolares']}", ip_cliente())
    except ErrorNegocio:
        devuelto = paypal.devolver(cobro["captura"])
        current_app.logger.warning("Pago en línea de %s que ya no se esperaba (devuelto: %s)",
                                   datos["codigo"], devuelto)
        flash(t("Tu reserva ya no esperaba ese pago (venció o se canceló): te devolvimos el dinero "
                "en PayPal.") if devuelto else
              t("Tu reserva ya no esperaba ese pago. Escríbenos con tu código para devolverte el "
                "dinero."), "error")
        return ver_reserva
    if resultado["pagada"] and not resultado["repetido"]:
        avisos.pago_verificado(datos["codigo"], resultado["familia"])
    if resultado["pagada"]:
        flash(t("¡Pago recibido! Tu reserva {codigo} quedó pagada y tu boleto ya está listo.",
                codigo=datos["codigo"]), "exito")
    else:
        flash(t("Pago recibido. Falta pagar el resto antes del zarpe."), "exito")
    return ver_reserva


@bp.route("/reservas/<codigo>/paypal/cancelado")
def paypal_cancelado(codigo):
    datos = _reserva_o_404(codigo)
    flash(t("No se hizo ningún cobro. Tu reserva sigue esperando el pago hasta el {plazo}.",
            plazo=formato.fecha_hora(datos["vence_en"])) if datos["vence_en"] else
          t("No se hizo ningún cobro."), "info")
    return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)


@bp.route("/reservas/<codigo>/paypal/simulado")
def paypal_simulado(codigo):
    """La pasarela de práctica (PAYPAL_MODO=simulado): solo en la PC, nunca en internet."""
    if paypal.modo() != "simulado":
        abort(404)
    datos = _reserva_o_404(codigo)
    orden = request.args.get("token", "")
    return render_template("reservas/paypal_simulado.html", r=datos, orden=orden,
                           saldo=_saldo(datos))


def _whatsapp_del_turista(datos):
    """v2.16: el turista se manda su reserva por WhatsApp (a sí mismo o a su grupo): el código, el
    viaje y el enlace, en el idioma de la página. Sin documento ni teléfono (D-73)."""
    zarpe = datos["fecha_hora_zarpe"]
    texto = texto_plano("Mi reserva en Titicaca Vivo: {codigo} · {ruta} · {fecha}, zarpe {hora} · "
                        "{muelle}", codigo=datos["codigo"], ruta=datos["ruta_nombre"],
                        fecha=formato.fecha_larga(zarpe), hora=formato.hora(zarpe),
                        muelle=datos["muelle_salida"])
    enlace = avisos.enlace_publico("reservas.ver", codigo=datos["codigo"])
    return whatsapp.enlace(f"{texto}\n{enlace}")


# --- v2.20 (D-133): «Enviar a mi correo» -------------------------------------------------------

def _se_puede_mandar_por_correo(datos):
    """Con un correo guardado y una reserva que sigue en pie: por pagar (a tiempo), confirmada,
    pagada o abordada, en una salida que no está suspendida ni cancelada."""
    en_pie = datos["estado"] in ESTADOS_CON_BOLETO or (datos["estado"] == "pendiente_pago"
                                                       and datos["vigente"])
    return bool(datos["correo"]) and en_pie and datos["salida_estado"] not in ("suspendida",
                                                                               "cancelada")


def _clave_del_correo_de_la_reserva():
    """El límite de envíos cuenta por reserva, no por IP: nadie llena de correos la bandeja del
    titular, aunque cambie de red."""
    return "correo:" + modelo_reserva.normalizar_codigo(request.view_args.get("codigo", ""))


@bp.route("/reservas/<codigo>/correo", methods=["POST"])
@limitador.limit(lambda: current_app.config["LIMITE_CORREOS_RESERVA"],
                 key_func=_clave_del_correo_de_la_reserva)
def mandar_correo(codigo):
    """Manda la reserva al correo que ya tiene guardado, nunca a otro: el formulario no lleva
    ningún correo, así la página no sirve para escribirle a cualquiera."""
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    if not _se_puede_mandar_por_correo(datos):
        flash(t("Esta reserva no se puede enviar por correo."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    modelo_reserva.anotar_envio_por_correo(datos["id"], datos["codigo"], ip_cliente())
    avisos.reserva_registrada(datos["codigo"], reenvio=True)
    flash(t("Te enviamos tu reserva a {correo}. Si no la ves, revisa también la carpeta de spam.",
            correo=datos["correo"]), "exito")
    return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)


# --- v2.21: «Enviar a mi WhatsApp» (observación de una compañera) -----------------------------

def _se_puede_mandar_por_whatsapp(datos):
    """Como el correo, pero al celular que dejó, y solo si el WhatsApp de la agencia está listo."""
    return (bool(datos["telefono"]) and whatsapp_api.disponible()
            and _se_puede_mandar_por_correo({**datos, "correo": datos["telefono"]}))


@bp.route("/reservas/<codigo>/whatsapp", methods=["POST"])
@limitador.limit(lambda: current_app.config["LIMITE_WHATSAPP_RESERVA"],
                 key_func=lambda: "whatsapp:" + _clave_del_correo_de_la_reserva())
def mandar_whatsapp(codigo):
    """El servidor le manda la reserva (y el boleto en PDF, si ya lo tiene) al celular que ya tiene
    guardado, nunca a otro: el formulario no lleva ningún número."""
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    if not _se_puede_mandar_por_whatsapp(datos):
        flash(t("Esta reserva no se puede enviar por WhatsApp."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    modelo_reserva.anotar_envio_por_correo(datos["id"], datos["codigo"], ip_cliente(),
                                           accion="reserva_por_whatsapp")
    avisos.reserva_registrada(datos["codigo"], reenvio=True, canales=("whatsapp",))
    flash(t("Te enviamos tu reserva por WhatsApp al celular que terminas en {final}.",
            final=datos["telefono"][-3:]), "exito")
    return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)


# --- v2.21: «¿Perdiste tu código?» (observación de un compañero) -------------------------------

def _clave_del_contacto():
    """El freno por destino: el correo o celular escrito (así nadie le llena la bandeja o el
    WhatsApp a otra persona aunque cambie de red)."""
    return "contacto:" + " ".join((request.form.get("contacto") or "").lower().split())


@bp.route("/mi-reserva/olvide", methods=["GET", "POST"])
@limitador.limit(lambda: current_app.config["LIMITE_RECUPERAR_CODIGO"], methods=["POST"])
@limitador.limit(lambda: current_app.config["LIMITE_RECUPERAR_POR_CONTACTO"], methods=["POST"],
                 key_func=_clave_del_contacto)
def olvide_codigo():
    formulario = FormularioOlvideCodigo()
    codigo_http = 200
    if formulario.is_submitted():
        if not formulario.validate():
            codigo_http = 422
        else:
            try:
                correo, telefono = modelo_reserva.limpiar_contacto(formulario.contacto.data)
            except ErrorValidacion as error:
                formulario.contacto.errors = [mensaje(error.errores["contacto"])]
                codigo_http = 422
            else:
                avisos.codigos_perdidos(correo, telefono)
                # El mismo mensaje haya o no reservas con ese dato (no se da pista de quién reservó)
                flash(t("Si hay reservas con ese dato, te enviamos sus códigos. Revisa tu correo "
                        "(también la carpeta de spam) o tu WhatsApp."), "info")
                return redirect(url_for("reservas.mi_reserva"), code=303)
    traducir_formulario(formulario)
    return render_template("reservas/olvide_codigo.html", f=formulario), codigo_http


def _acceso_fallido(respuesta):
    # Solo cuentan para el freno los intentos con código o documento equivocados (401):
    # el turista que acierta (303) puede volver a su reserva cuantas veces quiera.
    return respuesta.status_code == 401


@bp.route("/mi-reserva", methods=["GET", "POST"])
@limitador.limit(lambda: current_app.config["LIMITE_INTENTOS_MI_RESERVA"], methods=["POST"],
                 deduct_when=_acceso_fallido)
def mi_reserva():
    formulario = FormularioMiReserva()
    if request.method == "GET" and request.args.get("codigo"):
        formulario.codigo.data = modelo_reserva.normalizar_codigo(request.args["codigo"])
    codigo_http, error_general = 200, None
    if formulario.is_submitted():
        if not formulario.validate():
            codigo_http = 422
        elif modelo_reserva.validar_acceso(formulario.codigo.data,
                                           formulario.numero_documento.data):
            _dar_acceso(formulario.codigo.data)
            return redirect(url_for("reservas.ver", codigo=formulario.codigo.data), code=303)
        else:
            # Mismo mensaje si falla el código o el documento: no se da pista de cuál está mal.
            error_general = t("No encontramos una reserva con ese código y ese documento.")
            codigo_http = 401
    traducir_formulario(formulario)
    return render_template("reservas/mi_reserva.html", f=formulario,
                           error_general=error_general), codigo_http


# --- Boleto con QR (HTML y PDF) ------------------------------------------------------------------

@bp.route("/reservas/<codigo>/boleto")
def boleto(codigo):
    datos = _reserva_o_404(codigo)
    if not (_tiene_acceso(datos["codigo"]) or _es_de_oficina()):
        return _pedir_acceso(datos)
    if datos["estado"] not in ESTADOS_CON_BOLETO:
        flash(t("El boleto estará listo cuando la reserva esté confirmada o pagada."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]))
    pasajeros = modelo_reserva.pasajeros(datos["id"])
    url_qr = qr.url_de_abordaje(datos["codigo"])
    if request.args.get("formato") == "pdf":
        datos = {**datos, "estado_texto": formato.estado_reserva(datos["estado"])}
        contenido = pdf.boleto(datos, pasajeros, qr.png(url_qr))
        return Response(contenido, mimetype="application/pdf", headers={
            "Content-Disposition": f'inline; filename="boleto-{datos["codigo"]}.pdf"'})
    return render_template("reservas/boleto.html", r=datos, pasajeros=pasajeros,
                           qr_svg=qr.svg(url_qr, t("Código QR del boleto {codigo}",
                                                   codigo=datos["codigo"])))


# --- Reporte de pago (RN-06) ---------------------------------------------------------------------

@bp.route("/reservas/<codigo>/pago", methods=["GET", "POST"])
def pago(codigo):
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    if datos["estado"] != "pendiente_pago" or not datos["vigente"]:
        flash(t("Esta reserva no está esperando un pago."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]))

    saldo = max(datos["total"] - datos["pagado"] - datos["reportado"], 0)
    if saldo <= 0:
        flash(t("Ya reportaste el total. La agencia está verificando tu pago."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]))
    formulario = FormularioPago()
    formulario.metodo.choices = [(clave, nombre) for clave, nombre in metodos_de_pago()
                                 if clave in modelo_reserva.METODOS_QUE_SE_REPORTAN]
    if request.method == "GET":
        formulario.metodo.data = datos["metodo_pago_elegido"]
        formulario.monto.data = f"{saldo:.2f}"
    codigo_http, errores_sueltos = 200, []
    if formulario.is_submitted():
        if not formulario.validate():
            codigo_http = 422
        else:
            try:
                modelo_reserva.reportar_pago(
                    datos["codigo"], formulario.metodo.data, formulario.monto.data,
                    formulario.numero_operacion.data, ip=ip_cliente())
            except ErrorValidacion as error:
                errores_sueltos = _poner_errores(formulario, error.errores)
                codigo_http = 422
            except ErrorNegocio as error:
                errores_sueltos.append(mensaje(error.mensaje))
                codigo_http = 422
            else:
                flash(t("Recibimos tu reporte de pago. La agencia lo verificará pronto."), "exito")
                return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    traducir_formulario(formulario)
    return render_template("reservas/pago.html", r=datos, f=formulario, saldo=saldo,
                           errores_sueltos=errores_sueltos), codigo_http


# --- Salida suspendida: reprogramar o pedir la devolución (RN-11) ---------------------------

@bp.route("/reservas/<codigo>/reprogramar", methods=["GET", "POST"])
def reprogramar(codigo):
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    if not modelo_reprogramacion.puede(datos):
        flash(t("Esta reserva no necesita reprogramarse: su salida no está suspendida."), "info")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]))
    formulario = FormularioReprogramar()
    formulario.salida_id.choices = [
        (o["salida_id"], f"{formato.fecha_hora(o['fecha_hora_zarpe'])} · "
                         + t("{n} libres", n=o["libres"])
                         + (" · ⚠ " + t("alerta en el lago") if o["afectada_por_alerta"] else ""))
        for o in modelo_reprogramacion.opciones(datos["codigo"])]
    codigo_http, sueltos = 200, []
    if formulario.is_submitted():
        if not formulario.validate():
            codigo_http = 422
        else:
            try:
                modelo_reprogramacion.reprogramar(datos["codigo"], formulario.salida_id.data,
                                                  ip=ip_cliente())
            except ErrorNegocio as error:
                sueltos, codigo_http = [mensaje(error.mensaje)], 422
            else:
                flash(t("¡Listo! Tu reserva {codigo} pasó a la nueva salida. Tu código, tus pagos "
                        "y tu boleto siguen valiendo.", codigo=datos["codigo"]), "exito")
                return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    traducir_formulario(formulario)
    return render_template("reservas/reprogramar.html", r=datos, f=formulario, sueltos=sueltos,
                           personas=len(modelo_reserva.pasajeros(datos["id"])),
                           plazo_devolucion=modelo_reprogramacion.plazo_para_pedir(
                               datos["fecha_hora_zarpe"]),
                           dias_devolver=current_app.config["DIAS_DEVOLVER"]), codigo_http


@bp.route("/reservas/<codigo>/devolucion", methods=["POST"])
def devolucion(codigo):
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    try:
        monto = modelo_reprogramacion.pedir_devolucion(datos["codigo"], ip=ip_cliente())
    except ErrorNegocio as error:
        flash(mensaje(error.mensaje), "error")
        return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    if monto:
        hasta = modelo_reprogramacion.plazo_para_devolver(modelo_reprogramacion._ahora())
        flash(t("Tu reserva quedó cancelada. La agencia te devolverá {monto} a más tardar el "
                "{fecha} y se comunicará contigo.", monto=formato.soles(monto),
                fecha=formato.fecha_larga(hasta)), "exito")
    else:
        flash(t("Tu reserva quedó cancelada, sin costo."), "exito")
    return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)


# --- Reseña (RN-13) -------------------------------------------------------------------------------

@bp.route("/reservas/<codigo>/resena", methods=["GET", "POST"])
def resena(codigo):
    datos = _reserva_o_404(codigo)
    if not _tiene_acceso(datos["codigo"]):
        return _pedir_acceso(datos)
    motivo = modelo_resena.por_que_no(modelo_resena.para_la_reserva(datos["codigo"]))
    formulario = FormularioResena()
    codigo_http, sueltos = 200, []
    if formulario.is_submitted() and not motivo:
        if not formulario.validate():
            codigo_http = 422
        else:
            try:
                modelo_resena.crear(datos["codigo"], formulario.puntuacion.data,
                                    formulario.comentario.data, textos.idioma(), ip_cliente())
            except ErrorValidacion as error:
                sueltos, codigo_http = _poner_errores(formulario, error.errores), 422
            except ErrorNegocio as error:
                sueltos, codigo_http = [mensaje(error.mensaje)], 422
            else:
                flash(t("¡Gracias! Tu opinión se publicará cuando la agencia la revise."), "exito")
                return redirect(url_for("reservas.ver", codigo=datos["codigo"]), code=303)
    elif formulario.is_submitted():
        codigo_http = 422
    traducir_formulario(formulario)
    return render_template("reservas/resena.html", r=datos, f=formulario, sueltos=sueltos,
                           motivo=mensaje(motivo) if motivo else None), codigo_http
