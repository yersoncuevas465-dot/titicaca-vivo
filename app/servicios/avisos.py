"""El turista recibe por correo lo que pasa con su reserva, sin tener que volver a la página.

- v2.16 (D-128) al reservar: el código, el viaje, cuánto y cómo pagar (con Yape o Plin, hasta
  cuándo se guarda el lugar) y el enlace a su reserva.
- v2.16 cuando la agencia verifica su pago: el enlace a su boleto con QR (v2.17: y el PDF).
- v2.18 (D-131) cuando la agencia rechaza su pago: el motivo y hasta cuándo puede reportarlo de
  nuevo.
- v2.18 cuando su salida se suspende (a mano o por una alerta del lago): el motivo y el enlace
  para reprogramar o pedir la devolución (RN-11).
- v2.20 (D-133) cuando él mismo lo pide desde su reserva («Enviar a mi correo»): la reserva con su
  estado de ahora, solo al correo que ya tiene guardado.

v2.21 (observación de una compañera): cada aviso sale también por WhatsApp al celular que dejó,
con su boleto en PDF cuando ya lo tiene, sin que el turista tenga que hacer nada (servicios/
whatsapp_api.py, API oficial de WhatsApp Cloud). Y si perdió su código, se lo mandamos al correo o
al celular que dejó al reservar (codigos_perdidos).

Sale en el idioma en que reservó (turista.idioma), aunque lo dispare el operador desde el panel.
No lleva el número de documento ni el teléfono (como el mensaje de WhatsApp, D-73): el enlace pide
el documento del titular para abrir la reserva, igual que «Mi reserva».

Con correo de verdad (CORREO_SIMULAR=0) el envío va en otro hilo: si el servidor de correo tarda o
no responde, la página no espera los 15 segundos del timeout. Simulado, se escribe al instante en
la ventana del servidor. Y un aviso que falla nunca rompe la página: la reserva, el pago o la
suspensión ya quedaron hechos (se anota en el registro).
"""

import functools
import threading

from flask import current_app, request, url_for

from app.modelos import reprogramacion as modelo_reprogramacion
from app.modelos import reserva as modelo_reserva
from app.servicios import correo, formato, pdf, qr, qr_cobro, whatsapp_api
from app.servicios.textos import en_idioma, texto_plano

CON_BOLETO = ("confirmada", "pagada", "abordada")       # como en la página de la reserva
CANALES = ("correo", "whatsapp")                          # v2.21: por dónde sale cada aviso


def _nunca_rompe(funcion):
    """v2.18: si preparar el aviso falla (la base, el PDF...), se anota en el registro y la página
    sigue: lo que hizo la persona ya quedó guardado. Devuelve None en ese caso."""
    @functools.wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except Exception:
            current_app.logger.exception("No se pudo preparar el aviso %s", funcion.__name__)
            return None
    return envoltura


def enlace_publico(endpoint, **valores):
    """La dirección completa de una página (para un correo o un mensaje de WhatsApp)."""
    base = current_app.config.get("URL_PUBLICA") or request.host_url
    return base.rstrip("/") + url_for(endpoint, **valores)


@_nunca_rompe
def reserva_registrada(codigo, reenvio=False, canales=CANALES):
    """El aviso al titular de la reserva recién hecha, por correo y por WhatsApp (v2.21).
    v2.20: con reenvio=True es la reserva que el titular pidió desde su página, con su estado de
    ahora (por pagar, confirmada o pagada, con el boleto si ya lo tiene).
    Devuelve el hilo del correo, o None si no hubo hilo."""
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not (datos["correo"] or datos["telefono"]):
        return None
    with en_idioma(datos["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Tu reserva {codigo}", codigo=codigo)
        inicio = texto_plano("Te enviamos tu reserva {codigo}, como lo pediste." if reenvio
                             else "Tu reserva {codigo} quedó registrada.", codigo=codigo)
        lineas = [texto_plano("Hola, {nombres}:", nombres=datos["nombres"]), "", inicio, "",
                  *_viaje(datos), *_noches(datos), ""]
        saldo = datos["total"] - datos["pagado"]
        if datos["estado"] == "pendiente_pago":
            lineas += [*_como_pagar(datos, saldo), ""]
        elif saldo > 0:
            lineas += [texto_plano("Pagas {monto} en el muelle, antes de subir a la lancha.",
                                   monto=formato.soles(saldo)), ""]
        adjuntos = []
        if datos["estado"] in CON_BOLETO:        # v2.17: pagará en el muelle, ya tiene boleto
            adjuntos.append(_boleto(datos))
            lineas += [texto_plano("Te adjuntamos tu boleto en PDF: muéstralo al subir a la "
                                   "lancha."), ""]
        lineas += [texto_plano("Para ver tu reserva, pagar o descargar tu boleto (te pedirá el "
                               "documento del titular):"),
                   enlace_publico("reservas.mi_reserva", codigo=codigo), "", *_firma(codigo)]
    return _avisar(datos, asunto, "\n".join(lineas), adjuntos, canales)


@_nunca_rompe
def pago_verificado(codigo, familia=None):
    """El correo al titular cuando la agencia verificó su pago y la reserva quedó pagada."""
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not (datos["correo"] or datos["telefono"]):
        return None
    with en_idioma(datos["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Tu reserva {codigo} está pagada", codigo=codigo)
        lineas = [texto_plano("Hola, {nombres}:", nombres=datos["nombres"]), "",
                  texto_plano("Verificamos tu pago: tu reserva {codigo} quedó pagada.",
                              codigo=codigo), "",
                  *_viaje(datos)]
        if familia:
            lineas.append(texto_plano("Tu noche en la comunidad: te recibe la {familia}.",
                                      familia=familia))
        lineas += ["", texto_plano("Te adjuntamos tu boleto en PDF: muéstralo al subir a la "
                                   "lancha."),
                   texto_plano("También lo ves aquí (te pedirá el documento del titular):"),
                   enlace_publico("reservas.boleto", codigo=codigo), "", *_firma(codigo)]
        adjuntos = [_boleto(datos)]
    return _avisar(datos, asunto, "\n".join(lineas), adjuntos)


@_nunca_rompe
def pago_rechazado(codigo, motivo):
    """v2.18: el correo al titular cuando la agencia rechazó el pago que reportó. Con la reserva
    todavía pendiente, le dice hasta cuándo se guarda su lugar para reportarlo de nuevo (D-09)."""
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not (datos["correo"] or datos["telefono"]):
        return None
    with en_idioma(datos["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Revisa el pago de tu reserva {codigo}",
                             codigo=codigo)
        lineas = [texto_plano("Hola, {nombres}:", nombres=datos["nombres"]), "",
                  texto_plano("No pudimos verificar el pago que reportaste para tu reserva "
                              "{codigo}.", codigo=codigo),
                  texto_plano("Motivo: {motivo}", motivo=motivo), ""]
        if datos["estado"] == "pendiente_pago" and datos["vigente"]:
            lineas += [texto_plano("Guardamos tu lugar hasta el {plazo}. Revisa el monto y el "
                                   "número de operación y repórtalo de nuevo desde tu reserva:",
                                   plazo=formato.fecha_hora(datos["vence_en"]))]
        else:
            lineas += [texto_plano("Puedes ver tu reserva aquí:")]
        lineas += [enlace_publico("reservas.mi_reserva", codigo=codigo),
                   texto_plano("(Te pedirá el documento del titular.)"), "", *_firma(codigo)]
    return _avisar(datos, asunto, "\n".join(lineas))


@_nunca_rompe
def salida_suspendida(salida_id):
    """v2.18: el correo a cada reserva de la salida que puede reprogramar o pedir la devolución y
    dejó correo (RN-11). Devuelve a cuántas reservas se les avisó."""
    codigos = modelo_reserva.para_avisar_suspension(salida_id)
    for codigo in codigos:
        _aviso_de_suspension(codigo)
    return len(codigos)


def _aviso_de_suspension(codigo):
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not (datos["correo"] or datos["telefono"]):
        return
    with en_idioma(datos["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Tu salida del {fecha} está suspendida",
                             fecha=formato.fecha_larga(datos["fecha_hora_zarpe"]))
        lineas = [texto_plano("Hola, {nombres}:", nombres=datos["nombres"]), "",
                  texto_plano("La salida de tu reserva {codigo} está suspendida.", codigo=codigo),
                  *_viaje(datos)]
        if datos["motivo_estado"]:
            lineas.append(texto_plano("Motivo: {motivo}", motivo=datos["motivo_estado"]))
        lineas += ["", texto_plano("Puedes pasar tu reserva a otra salida de la misma ruta o, si "
                                   "ya pagaste, pedir la devolución de tu dinero. Hazlo desde tu "
                                   "reserva (te pedirá el documento del titular):"),
                   texto_plano("Tienes hasta el {fecha} para elegir; la agencia te devuelve el "
                               "dinero en {dias} días como máximo.",
                               fecha=formato.fecha_larga(modelo_reprogramacion.plazo_para_pedir(
                                   datos["fecha_hora_zarpe"])),
                               dias=current_app.config["DIAS_DEVOLVER"]),
                   enlace_publico("reservas.mi_reserva", codigo=codigo), "", *_firma(codigo)]
    _avisar(datos, asunto, "\n".join(lineas))


@_nunca_rompe
def codigos_perdidos(correo_escrito=None, telefono=None):
    """v2.21 (observación de un compañero): quien perdió su código escribe el correo o el celular
    que dejó al reservar y le mandamos ahí sus reservas (las de los últimos 30 días y las que
    vienen). Al correo escrito o, si escribió un celular, por WhatsApp y al correo que tenga
    guardado. La página responde lo mismo haya o no reservas: así no sirve para averiguar si
    alguien reservó. Devuelve cuántas reservas se mandaron."""
    filas = modelo_reserva.codigos_por_contacto(correo_escrito, telefono)
    if not filas:
        return 0
    primera = filas[0]
    with en_idioma(primera["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Los códigos de tus reservas")
        lineas = [texto_plano("Hola, {nombres}:", nombres=primera["nombres"]), "",
                  texto_plano("Nos pediste los códigos de tus reservas. Son estos:"), ""]
        for f in filas:
            zarpe = f["fecha_hora_zarpe"]
            lineas.append(texto_plano("{codigo} · {ruta} · {fecha}, zarpe {hora}",
                                      codigo=f["codigo"], ruta=f["ruta_nombre"],
                                      fecha=formato.fecha_larga(zarpe), hora=formato.hora(zarpe)))
        lineas += ["", texto_plano("Ábrelas en «Mi reserva» con el código y el documento del "
                                   "titular:"),
                   enlace_publico("reservas.mi_reserva"), "",
                   texto_plano("Si no lo pediste tú, no hagas nada: tus reservas siguen igual."),
                   texto_plano("Titicaca Vivo · Puno, lago Titicaca")]
    texto = "\n".join(lineas)
    if correo_escrito:
        _enviar(correo_escrito, asunto, texto)
    else:
        guardados = {f["correo"] for f in filas if f["correo"]}
        for destino in sorted(guardados):
            _enviar(destino, asunto, texto)
        if whatsapp_api.disponible():
            _por_whatsapp(telefono, f"{asunto}\n{texto}")
    modelo_reserva.anotar_codigos_enviados(len(filas), "correo" if correo_escrito else "celular",
                                           request.remote_addr)
    return len(filas)


def _avisar(datos, asunto, texto, adjuntos=(), canales=CANALES):
    """v2.21: el aviso por correo (si dejó uno) y por WhatsApp (si dejó celular y el WhatsApp de
    la agencia está listo). El boleto, si va, sale en los dos. Devuelve el hilo del correo."""
    hilo = None
    if "correo" in canales and datos["correo"]:
        hilo = _enviar(datos["correo"], asunto, texto, adjuntos)
    if "whatsapp" in canales and datos["telefono"] and whatsapp_api.disponible():
        documento = next(((nombre, contenido) for nombre, contenido, _ in adjuntos), None)
        _por_whatsapp(datos["telefono"], f"{asunto}\n{texto}", documento)
    return hilo


def _boleto(datos):
    """v2.17: el boleto en PDF, el mismo de la página (con el QR que lee el guía), en el idioma
    del correo. Los documentos van ocultos salvo sus 3 últimos dígitos, como en la página."""
    datos_pdf = {**datos, "estado_texto": formato.estado_reserva(datos["estado"])}
    contenido = pdf.boleto(datos_pdf, modelo_reserva.pasajeros(datos["id"]),
                           qr.png(qr.url_de_abordaje(datos["codigo"])))
    return (f"boleto-{datos['codigo']}.pdf", contenido, "application/pdf")


def _viaje(datos):
    zarpe = datos["fecha_hora_zarpe"]
    pasajeros = len(modelo_reserva.pasajeros(datos["id"]))
    return [texto_plano("Viaje: {ruta}", ruta=datos["ruta_nombre"]),
            texto_plano("Zarpe: {fecha}, a las {hora}, desde {muelle}",
                        fecha=formato.fecha_larga(zarpe), hora=formato.hora(zarpe),
                        muelle=datos["muelle_salida"]),
            texto_plano("Pasajeros: {cantidad} · Total: {total}", cantidad=pasajeros,
                        total=formato.soles(datos["total"]))]


def _noches(datos):
    """v2.20: la familia que lo recibe, si la reserva ya la tiene asignada (como en su página)."""
    return [texto_plano("Noche del {fecha}: te recibe la {familia} en {comunidad}.",
                        fecha=formato.fecha_larga(h["fecha_noche"]), familia=h["nombre_familia"],
                        comunidad=h["comunidad"])
            for h in modelo_reserva.hospedajes(datos["id"])]


def _como_pagar(datos, saldo):
    """Con Yape o Plin: cuánto, a qué número, el QR y hasta cuándo se guarda el lugar (RN-05)."""
    config = current_app.config
    medio = datos["metodo_pago_elegido"]
    if medio == "paypal":                    # v2.21: con tarjeta o PayPal, desde su reserva
        return [texto_plano("Falta tu pago: {monto}. Págalo con tarjeta o PayPal desde tu reserva "
                            "antes del {plazo}; si no, el lugar se libera.",
                            monto=formato.soles(saldo),
                            plazo=formato.fecha_hora(datos["vence_en"]))]
    nombre = qr_cobro.MEDIOS.get(medio) or formato.METODOS_PAGO.get(medio, medio)
    lineas = [texto_plano("Falta tu pago: {monto} por {medio}.", monto=formato.soles(saldo),
                          medio=texto_plano(nombre))]
    if medio == "transferencia" and config["BANCO_DATOS"]:
        lineas.append(texto_plano("Cuenta: {cuenta}", cuenta=config["BANCO_DATOS"]))
    numero = {"yape": config["YAPE_NUMERO"], "plin": config["PLIN_NUMERO"]}.get(medio)
    if numero:
        titular = f" ({config['TITULAR_COBRO']})" if config["TITULAR_COBRO"] else ""
        lineas.append(texto_plano("Número de {medio}: {numero}", medio=nombre, numero=numero)
                      + titular)
    if qr_cobro.hay(medio):
        lineas.append(texto_plano("En tu reserva está el QR de {medio} para pagar escaneándolo.",
                                  medio=nombre))
    lineas.append(texto_plano("Guardamos tu lugar hasta el {plazo}. Paga y reporta el número de "
                              "operación en tu reserva antes de esa hora; si no, el lugar se "
                              "libera.", plazo=formato.fecha_hora(datos["vence_en"])))
    return lineas


def _firma(codigo):
    lineas = [texto_plano("Guarda tu código: {codigo}.", codigo=codigo)]
    if correo.responder_a():                 # v2.18: la respuesta llega a la agencia (D-131)
        lineas.append(texto_plano("¿Dudas? Responde este correo y te ayudamos."))
    return [*lineas, texto_plano("Titicaca Vivo · Puno, lago Titicaca")]


def _enviar(destino, asunto, texto, adjuntos=()):
    """Simulado: al instante. De verdad: en otro hilo, para que la página no espere al servidor
    de correo. Devuelve ese hilo (o None)."""
    app = current_app._get_current_object()
    if app.config["CORREO_SIMULAR"]:
        correo.enviar(destino, asunto, texto, adjuntos)
        return None
    hilo = threading.Thread(target=_enviar_en_hilo, args=(app, destino, asunto, texto, adjuntos),
                            daemon=True, name="correo-al-turista")
    hilo.start()
    return hilo


def _enviar_en_hilo(app, destino, asunto, texto, adjuntos):
    with app.app_context():
        correo.enviar(destino, asunto, texto, adjuntos)


def _por_whatsapp(telefono, texto, documento=None):
    """v2.21: como _enviar, pero por WhatsApp. Simulado: al instante; de verdad: en otro hilo."""
    app = current_app._get_current_object()
    if app.config["WHATSAPP_SIMULAR"]:
        whatsapp_api.enviar(telefono, texto, documento)
        return None
    hilo = threading.Thread(target=_whatsapp_en_hilo, args=(app, telefono, texto, documento),
                            daemon=True, name="whatsapp-al-turista")
    hilo.start()
    return hilo


def _whatsapp_en_hilo(app, telefono, texto, documento):
    with app.app_context():
        whatsapp_api.enviar(telefono, texto, documento)
