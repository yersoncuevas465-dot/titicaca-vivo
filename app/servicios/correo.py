"""Envío de correos: el código para recuperar la contraseña (D-111), la cuenta de cliente y la
reserva y el boleto del turista (v2.16).

Con CORREO_SIMULAR=1 (el valor por defecto) no sale nada a internet: el mensaje se escribe
en la ventana donde corre el servidor (la de INICIAR.bat o la terminal de VS Code). Así la
demostración funciona sin internet y sin una cuenta de correo. Para enviarlo de verdad se
pone CORREO_SIMULAR=0 y:
- en la PC, los datos SMTP en el .env (con Gmail, una "contraseña de aplicación");
- en la nube (v2.17, D-130), CORREO_API=resend o brevo con su clave: Render y Railway no dejan
  salir el correo por SMTP en sus planes baratos, pero sí por HTTPS.

El registro (logs/app.log) nunca guarda el texto del correo (llevaría el código) ni la clave.
"""

import base64
import json
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import parseaddr

from flask import current_app

SIMULADO, ENVIADO, FALLO = "simulado", "enviado", "error"
# v2.17: las APIs de correo por HTTPS (la dirección sale de aquí, nunca de lo que se escribe).
APIS = {
    "resend": "https://api.resend.com/emails",
    "brevo": "https://api.brevo.com/v3/smtp/email",
}


def oculto(correo):
    """e***@titicaca-vivo.example: para el registro, sin el correo completo."""
    usuario, _, dominio = (correo or "").partition("@")
    return f"{usuario[:1]}***@{dominio}" if dominio else "(sin correo)"


def responder_a():
    """v2.18 (D-131): a dónde llegan las respuestas del turista. El remitente (reservas@...) no
    tiene buzón: sin esto, una respuesta rebotaría. CORREO_RESPONDER_A o, si está vacío, el
    correo público de la agencia (AGENCIA_CORREO). Vacío: el correo sale sin «Responder a»."""
    config = current_app.config
    return config.get("CORREO_RESPONDER_A") or config.get("AGENCIA_CORREO") or ""


def enviar(destino, asunto, texto, adjuntos=()):
    """Devuelve SIMULADO, ENVIADO o FALLO. Nunca lanza: un correo que falla no rompe la página.

    adjuntos: [(nombre, contenido en bytes, tipo)], por ejemplo el boleto en PDF (v2.17)."""
    config = current_app.config
    if config["CORREO_SIMULAR"]:
        sangria = "\n".join(f"      {linea}" for linea in texto.splitlines())
        archivos = "".join(f"  Adjunto: {nombre} ({len(contenido) // 1024 + 1} KB)\n"
                           for nombre, contenido, _ in adjuntos)
        print(f"\n  [CORREO SIMULADO] Para: {destino}\n  Asunto: {asunto}\n{archivos}{sangria}\n",
              flush=True)
        current_app.logger.info("Correo simulado a %s: %s", oculto(destino), asunto)
        return SIMULADO
    if config["CORREO_API"]:
        return _por_api(destino, asunto, texto, adjuntos)

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = config["SMTP_REMITENTE"] or config["SMTP_USUARIO"]
    mensaje["To"] = destino
    if responder_a():
        mensaje["Reply-To"] = responder_a()
    mensaje.set_content(texto)
    for nombre, contenido, tipo in adjuntos:
        principal, _, secundario = tipo.partition("/")
        mensaje.add_attachment(contenido, maintype=principal, subtype=secundario, filename=nombre)
    try:
        # timeout: si la red o el servidor de correo no responden, la página no se cuelga
        with smtplib.SMTP(config["SMTP_HOST"], config["SMTP_PUERTO"], timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(config["SMTP_USUARIO"], config["SMTP_CONTRASENA"])
            smtp.send_message(mensaje)
    except (OSError, smtplib.SMTPException) as error:
        current_app.logger.error("No se pudo enviar el correo a %s: %r", oculto(destino), error)
        return FALLO
    current_app.logger.info("Correo enviado a %s: %s", oculto(destino), asunto)
    return ENVIADO


def _por_api(destino, asunto, texto, adjuntos):
    """v2.17 (D-130): el correo por la API HTTPS de Resend o de Brevo (puerto 443, que la nube
    sí deja salir). Cada una pide el mismo correo con otros nombres de campos."""
    config = current_app.config
    api = config["CORREO_API"]
    if api not in APIS:
        current_app.logger.error("CORREO_API=%s no es una API conocida (resend o brevo).", api)
        return FALLO
    remitente = config["CORREO_REMITENTE"] or config["SMTP_REMITENTE"]
    archivos = [(nombre, base64.b64encode(contenido).decode("ascii"))
                for nombre, contenido, _ in adjuntos]
    if api == "resend":
        cuerpo = {"from": remitente, "to": [destino], "subject": asunto, "text": texto}
        if archivos:
            cuerpo["attachments"] = [{"filename": n, "content": c} for n, c in archivos]
        if responder_a():
            cuerpo["reply_to"] = [responder_a()]
        cabeceras = {"Authorization": f"Bearer {config['CORREO_API_CLAVE']}"}
    else:
        nombre, correo = parseaddr(remitente)
        cuerpo = {"sender": {"name": nombre or "Titicaca Vivo", "email": correo},
                  "to": [{"email": destino}], "subject": asunto, "textContent": texto}
        if archivos:
            cuerpo["attachment"] = [{"name": n, "content": c} for n, c in archivos]
        if responder_a():
            cuerpo["replyTo"] = {"email": responder_a()}
        cabeceras = {"api-key": config["CORREO_API_CLAVE"]}
    pedido = urllib.request.Request(  # noqa: S310 (la URL sale de APIS: https fijo)
        APIS[api], data=json.dumps(cuerpo).encode("utf-8"), method="POST",
        headers={**cabeceras, "Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": f"TiticacaVivo/{config['VERSION']}"})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as respuesta:  # noqa: S310
            respuesta.read(10_000)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        # Nunca se escribe la respuesta (puede traer el correo) ni la clave: solo el error.
        current_app.logger.error("No se pudo enviar el correo a %s por %s: %r",
                                 oculto(destino), api, error)
        return FALLO
    current_app.logger.info("Correo enviado a %s por %s: %s", oculto(destino), api, asunto)
    return ENVIADO
