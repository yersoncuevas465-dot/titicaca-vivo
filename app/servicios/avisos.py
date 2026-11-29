"""v2.16 (D-128): el turista recibe su reserva por correo, sin tener que volver a la página.

- Al reservar: el código, el viaje, cuánto y cómo pagar (con Yape o Plin, hasta cuándo se guarda
  el lugar) y el enlace a su reserva.
- Cuando la agencia verifica su pago: el enlace a su boleto con QR.

Sale en el idioma en que reservó (turista.idioma), aunque el pago lo verifique el operador desde
el panel. No lleva el número de documento ni el teléfono (como el mensaje de WhatsApp, D-73): el
enlace pide el documento del titular para abrir la reserva, igual que «Mi reserva».

Con correo de verdad (CORREO_SIMULAR=0) el envío va en otro hilo: si el servidor de correo tarda o
no responde, la reserva no espera los 15 segundos del timeout. Simulado, se escribe al instante en
la ventana del servidor.
"""

import threading

from flask import current_app, request, url_for

from app.modelos import reserva as modelo_reserva
from app.servicios import correo, formato, pdf, qr, qr_cobro
from app.servicios.textos import en_idioma, texto_plano

CON_BOLETO = ("confirmada", "pagada", "abordada")       # como en la página de la reserva


def enlace_publico(endpoint, **valores):
    """La dirección completa de una página (para un correo o un mensaje de WhatsApp)."""
    base = current_app.config.get("URL_PUBLICA") or request.host_url
    return base.rstrip("/") + url_for(endpoint, **valores)


def reserva_registrada(codigo):
    """El correo al titular de la reserva recién hecha. Sin correo, no hace nada.
    Devuelve el hilo del envío, o None si no hubo hilo."""
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not datos["correo"]:
        return None
    with en_idioma(datos["idioma"]):
        asunto = texto_plano("Titicaca Vivo · Tu reserva {codigo}", codigo=codigo)
        lineas = [texto_plano("Hola, {nombres}:", nombres=datos["nombres"]), "",
                  texto_plano("Tu reserva {codigo} quedó registrada.", codigo=codigo), "",
                  *_viaje(datos), ""]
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
    return _enviar(datos["correo"], asunto, "\n".join(lineas), adjuntos)


def pago_verificado(codigo, familia=None):
    """El correo al titular cuando la agencia verificó su pago y la reserva quedó pagada."""
    datos = modelo_reserva.buscar_por_codigo(codigo)
    if datos is None or not datos["correo"]:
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
    return _enviar(datos["correo"], asunto, "\n".join(lineas), adjuntos)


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


def _como_pagar(datos, saldo):
    """Con Yape o Plin: cuánto, a qué número, el QR y hasta cuándo se guarda el lugar (RN-05)."""
    config = current_app.config
    medio = datos["metodo_pago_elegido"]
    nombre = qr_cobro.MEDIOS.get(medio, medio)
    lineas = [texto_plano("Falta tu pago: {monto} por {medio}.", monto=formato.soles(saldo),
                          medio=nombre)]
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
    return [texto_plano("Guarda tu código: {codigo}.", codigo=codigo),
            texto_plano("Titicaca Vivo · Puno, lago Titicaca")]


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
