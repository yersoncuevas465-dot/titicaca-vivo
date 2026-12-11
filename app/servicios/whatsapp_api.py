"""v2.21 (observación de una compañera): el servidor le manda al turista, por WhatsApp y sin que
él tenga que hacer nada, lo que pasa con su reserva (los datos y su boleto en PDF), con la API
oficial de WhatsApp Cloud de Meta. Antes la página solo armaba un mensaje wa.me para que el
turista se lo enviara él mismo.

Como el correo (servicios/correo.py):
- WHATSAPP_SIMULAR=1 (por defecto): no sale nada a internet; el mensaje se escribe en la ventana
  del servidor. Así la demostración funciona sin una cuenta de Meta.
- Para enviarlo de verdad: WHATSAPP_SIMULAR=0, WHATSAPP_TOKEN y WHATSAPP_NUMERO_ID (los da Meta
  en developers.facebook.com, app de tipo «Business» con el producto WhatsApp).

Meta solo deja que una empresa escriba primero con una PLANTILLA aprobada (WhatsApp Manager >
Plantillas de mensajes). Usamos dos, de categoría «Utilidad», con una sola variable {{1}} donde va
el texto del aviso (en el idioma del turista):
- WHATSAPP_PLANTILLA (por ejemplo aviso_reserva): «Titicaca Vivo · {{1}} · titicacavivo.com».
- WHATSAPP_PLANTILLA_BOLETO (por ejemplo boleto_reserva): la misma, con un encabezado de tipo
  Documento: ahí va el PDF del boleto. Vacía: el boleto no se adjunta y va el enlace.

Nunca rompe la página: si Meta no responde o rechaza el mensaje, se anota en el registro (sin el
número completo ni el texto) y la reserva sigue igual. El número va en formato internacional sin
«+» (51 y los 9 dígitos de un celular peruano).
"""

import json
import re
import secrets
import urllib.error
import urllib.request

from flask import current_app

SIMULADO, ENVIADO, FALLO, SIN_NUMERO = "simulado", "enviado", "error", "sin número"
API = "https://graph.facebook.com/{version}/{numero_id}/{recurso}"


def configurado():
    """True si hay datos para enviarlo de verdad (la cuenta de Meta)."""
    config = current_app.config
    return bool(config["WHATSAPP_TOKEN"] and config["WHATSAPP_NUMERO_ID"]
                and config["WHATSAPP_PLANTILLA"])


def disponible():
    """¿La página puede decir «te lo enviamos por WhatsApp»? Con la cuenta de Meta, sí. Simulado,
    solo en la PC (la demostración): en internet sería mentirle al turista."""
    config = current_app.config
    if not config["WHATSAPP_SIMULAR"]:
        return configurado()
    return config["ENTORNO"] != "produccion"


def numero_internacional(telefono):
    """'987654321' → '51987654321'; '+33612345678' → '33612345678'; otro → None."""
    telefono = re.sub(r"[\s\-()]", "", telefono or "")
    if re.fullmatch(r"9\d{8}", telefono):
        return "51" + telefono
    if re.fullmatch(r"\+\d{7,15}", telefono):
        return telefono[1:]
    return None


def oculto(numero):
    """51987654321 → +51 ••••• 321 (para el registro)."""
    return f"+{numero[:2]} ••••• {numero[-3:]}" if numero else "(sin número)"


def _una_linea(texto):
    """Meta no acepta saltos de línea ni más de 4 espacios seguidos en una variable."""
    lineas = [" ".join(linea.split()) for linea in texto.splitlines()]
    return " · ".join(linea for linea in lineas if linea)[:1000]


def enviar(telefono, texto, documento=None):
    """Manda `texto` al celular (con el PDF `documento` = (nombre, bytes), si hay plantilla para
    él). Devuelve SIMULADO, ENVIADO, FALLO o SIN_NUMERO. Nunca lanza."""
    numero = numero_internacional(telefono)
    if numero is None:
        return SIN_NUMERO
    config = current_app.config
    if config["WHATSAPP_SIMULAR"]:
        adjunto = (f"  Adjunto: {documento[0]} ({len(documento[1]) // 1024 + 1} KB)\n"
                   if documento else "")
        sangria = "\n".join(f"      {linea}" for linea in texto.splitlines())
        print(f"\n  [WHATSAPP SIMULADO] Para: +{numero}\n{adjunto}{sangria}\n", flush=True)
        current_app.logger.info("WhatsApp simulado a %s", oculto(numero))
        return SIMULADO
    if not configurado():
        current_app.logger.error("WhatsApp: faltan WHATSAPP_TOKEN, WHATSAPP_NUMERO_ID o "
                                 "WHATSAPP_PLANTILLA: no se envió.")
        return FALLO
    try:
        componentes = [{"type": "body", "parameters": [{"type": "text",
                                                         "text": _una_linea(texto)}]}]
        plantilla = config["WHATSAPP_PLANTILLA"]
        if documento and config["WHATSAPP_PLANTILLA_BOLETO"]:
            plantilla = config["WHATSAPP_PLANTILLA_BOLETO"]
            media_id = _subir_pdf(*documento)
            componentes.insert(0, {"type": "header", "parameters": [
                {"type": "document", "document": {"id": media_id, "filename": documento[0]}}]})
        _pedir("messages", json.dumps({
            "messaging_product": "whatsapp", "to": numero, "type": "template",
            "template": {"name": plantilla,
                         "language": {"code": config["WHATSAPP_IDIOMA_PLANTILLA"]},
                         "components": componentes},
        }).encode("utf-8"), "application/json")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as error:
        # Nunca se escribe la respuesta (puede traer el número) ni el token: solo el error.
        current_app.logger.error("No se pudo enviar el WhatsApp a %s: %r", oculto(numero), error)
        return FALLO
    current_app.logger.info("WhatsApp enviado a %s", oculto(numero))
    return ENVIADO


def _pedir(recurso, cuerpo, tipo):
    config = current_app.config
    url = API.format(version=config["WHATSAPP_API_VERSION"],
                     numero_id=config["WHATSAPP_NUMERO_ID"], recurso=recurso)
    pedido = urllib.request.Request(  # noqa: S310 (la URL es https fija, de la configuración)
        url, data=cuerpo, method="POST",
        headers={"Authorization": f"Bearer {config['WHATSAPP_TOKEN']}", "Content-Type": tipo,
                 "Accept": "application/json", "User-Agent": f"TiticacaVivo/{config['VERSION']}"})
    with urllib.request.urlopen(pedido, timeout=15) as respuesta:  # noqa: S310
        return json.loads(respuesta.read(100_000).decode("utf-8") or "{}")


def _subir_pdf(nombre, contenido):
    """Sube el PDF a Meta (POST /media, multipart) y devuelve su id para el encabezado."""
    limite = "----TiticacaVivo" + secrets.token_hex(12)
    partes = []
    for campo, valor in (("messaging_product", "whatsapp"), ("type", "application/pdf")):
        partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="{campo}"\r\n\r\n'
                      f"{valor}\r\n".encode())
    partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="file"; '
                  f'filename="{nombre}"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
                  + contenido + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    respuesta = _pedir("media", b"".join(partes), f"multipart/form-data; boundary={limite}")
    return respuesta["id"]
