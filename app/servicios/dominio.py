"""v2.17 (D-129): el dominio propio de la agencia (Railway con un dominio comprado).

Con DOMINIO_PRINCIPAL=titicacavivo.com, toda visita que llega por otra dirección (la de Railway,
o www. si el principal va sin www) se manda al dominio principal, a la misma página. Así los
enlaces viejos (el QR de un boleto ya impreso, un mensaje de WhatsApp) siguen sirviendo y todos
ven una sola dirección. Sin la variable (la PC, Render) no hace nada.

- Solo GET y HEAD: un formulario enviado (POST) no se redirige, para no perder lo escrito.
- /salud no se redirige: la plataforma pregunta por ahí con su propia dirección.
- 302 y no 301: si el dominio se escribió mal, se corrige la variable y ningún navegador se
  queda con la redirección guardada.
- El destino sale de la configuración, nunca de la petición: no sirve para mandar a otro sitio.
"""

from flask import current_app, redirect, request


def normalizar(dominio):
    """'https://WWW.Ejemplo.com/' → 'www.ejemplo.com': minúsculas, sin protocolo ni ruta."""
    dominio = (dominio or "").strip().lower()
    for prefijo in ("https://", "http://"):
        dominio = dominio.removeprefix(prefijo)
    return dominio.split("/", 1)[0]


def configurar(app):
    principal = normalizar(app.config.get("DOMINIO_PRINCIPAL"))
    app.config["DOMINIO_PRINCIPAL"] = principal
    if principal and not app.config.get("URL_PUBLICA"):
        # El QR del boleto, los correos y el WhatsApp llevan el dominio propio.
        app.config["URL_PUBLICA"] = f"https://{principal}"
    app.before_request(redirigir_al_dominio)


def redirigir_al_dominio():
    principal = current_app.config["DOMINIO_PRINCIPAL"]
    if not principal or request.method not in ("GET", "HEAD") or request.path == "/salud":
        return None
    if request.host.lower().split(":", 1)[0] == principal:
        return None
    destino = f"https://{principal}{request.path}"
    if request.query_string:
        destino += "?" + request.query_string.decode("latin-1")
    return redirect(destino, code=302)
