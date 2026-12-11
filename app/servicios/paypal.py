"""v2.21 (observación de cinco compañeros): un pago universal y automático para el turista de
cualquier país. Yape y Plin son del Perú; con PayPal se paga con una tarjeta de crédito o de débito
(sin cuenta de PayPal) o con una cuenta de PayPal, y el pago queda VERIFICADO solo: la reserva pasa
a «pagada», se le asigna la familia si la ruta tiene noche y le llega su boleto, sin que el
operador revise nada.

Cómo funciona (API REST de PayPal, «Orders v2»), sin JavaScript de terceros (la CSP no lo deja):
1. crear_orden: el servidor crea la orden por el saldo de la reserva, en dólares (PayPal no cobra
   en soles), con el tipo de cambio de compra de SUNAT del día. En la orden van el código de la
   reserva y el monto en soles (custom_id): nadie los puede cambiar desde el navegador.
2. El turista paga en la página de PayPal y vuelve a /reservas/<código>/paypal/volver.
3. capturar: el servidor cobra la orden y revisa que sea de esa reserva y por ese monto. Si la
   reserva ya no se puede pagar (venció mientras pagaba), devolver() le regresa el dinero.

PAYPAL_MODO: «sandbox» (pruebas, con las cuentas de prueba de developer.paypal.com), «live» (de
verdad) o vacío (apagado: no se ofrece). «simulado» es solo para la PC (ENTORNO distinto de
produccion): una pasarela de práctica que no cobra nada; en internet nunca se activa.
"""

import base64
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from decimal import ROUND_UP, Decimal

from flask import current_app, url_for

BASES = {"sandbox": "https://api-m.sandbox.paypal.com", "live": "https://api-m.paypal.com"}
DOMINIOS = "https://www.paypal.com https://www.sandbox.paypal.com"
_token = {"valor": None, "vence": 0.0}
_simuladas = {}                          # modo simulado: orden → datos (solo en la PC)
_candado = threading.Lock()


class PagoNoDisponible(Exception):
    """PayPal no respondió o rechazó el pedido (el mensaje va al registro, no al turista)."""


def modo():
    config = current_app.config
    valor = config["PAYPAL_MODO"]
    if valor == "simulado":
        return "simulado" if config["ENTORNO"] != "produccion" else ""
    if valor in BASES and config["PAYPAL_CLIENTE_ID"] and config["PAYPAL_SECRETO"]:
        return valor
    return ""


def disponible():
    return bool(modo())


def en_dolares(soles, cambio):
    """S/ 160.00 con compra 3.48 → US$ 45.98 (hacia arriba: la agencia recibe sus soles)."""
    respaldo = Decimal(current_app.config["PAYPAL_TIPO_CAMBIO_RESPALDO"])
    tasa = (cambio or {}).get("compra") or respaldo
    return (Decimal(soles) / Decimal(tasa)).quantize(Decimal("0.01"), rounding=ROUND_UP), tasa


def crear_orden(codigo, soles, cambio):
    """Crea la orden por `soles` (en dólares) y devuelve (id de la orden, url para pagar, dólares,
    tasa)."""
    dolares, tasa = en_dolares(soles, cambio)
    if modo() == "simulado":
        orden = "SIM" + secrets.token_hex(8).upper()
        with _candado:
            _simuladas[orden] = {"codigo": codigo, "soles": Decimal(soles), "dolares": dolares,
                                 "estado": "CREATED"}
        return (orden, url_for("reservas.paypal_simulado", codigo=codigo, token=orden), dolares,
                tasa)
    cuerpo = {
        "intent": "CAPTURE",
        "purchase_units": [{
            "reference_id": codigo,
            "custom_id": f"{codigo}|{Decimal(soles):.2f}",
            "description": f"Titicaca Vivo · Reserva {codigo}",
            "amount": {"currency_code": "USD", "value": f"{dolares:.2f}"},
        }],
        "payment_source": {"paypal": {"experience_context": {
            "brand_name": "Titicaca Vivo",
            "shipping_preference": "NO_SHIPPING",
            "user_action": "PAY_NOW",
            "return_url": _absoluta("reservas.paypal_volver", codigo=codigo),
            "cancel_url": _absoluta("reservas.paypal_cancelado", codigo=codigo),
        }}},
    }
    respuesta = _pedir("POST", "/v2/checkout/orders", cuerpo,
                       {"PayPal-Request-Id": f"{codigo}-{secrets.token_hex(8)}"})
    pagar = next((enlace["href"] for enlace in respuesta.get("links", [])
                  if enlace.get("rel") in ("payer-action", "approve")), None)
    if not respuesta.get("id") or not pagar:
        raise PagoNoDisponible("PayPal no devolvió el enlace para pagar")
    return respuesta["id"], pagar, dolares, tasa


def capturar(orden):
    """Cobra la orden (si ya estaba cobrada, la lee). Devuelve {estado, captura, dolares,
    codigo, soles} o lanza PagoNoDisponible."""
    if modo() == "simulado":
        with _candado:
            datos = _simuladas.get(orden)
            if datos is None:
                raise PagoNoDisponible("orden simulada desconocida")
            datos["estado"] = "COMPLETED"
            datos.setdefault("captura", "SIMCAP" + secrets.token_hex(6).upper())
        return {"estado": "COMPLETED", "captura": datos["captura"], "dolares": datos["dolares"],
                "codigo": datos["codigo"], "soles": datos["soles"]}
    try:
        respuesta = _pedir("POST", f"/v2/checkout/orders/{urllib.parse.quote(orden)}/capture",
                           {}, {"PayPal-Request-Id": f"capturar-{orden}"})
    except PagoNoDisponible:
        # Si ya se cobró (volvió dos veces, o recargó), PayPal no la cobra de nuevo: se lee.
        respuesta = _pedir("GET", f"/v2/checkout/orders/{urllib.parse.quote(orden)}")
    unidad = (respuesta.get("purchase_units") or [{}])[0]
    capturas = (unidad.get("payments") or {}).get("captures") or [{}]
    custom = unidad.get("custom_id") or capturas[0].get("custom_id") or ""
    codigo, _, soles = custom.partition("|")
    return {"estado": capturas[0].get("status") or respuesta.get("status"),
            "captura": capturas[0].get("id"),
            "dolares": Decimal((capturas[0].get("amount") or {}).get("value") or "0"),
            "codigo": codigo, "soles": Decimal(soles or "0")}


def devolver(captura):
    """Devuelve todo lo cobrado (la reserva ya no se podía pagar). True si PayPal lo aceptó."""
    if modo() == "simulado":
        return True
    try:
        _pedir("POST", f"/v2/payments/captures/{urllib.parse.quote(captura)}/refund", {},
               {"PayPal-Request-Id": f"devolver-{captura}"})
    except PagoNoDisponible:
        current_app.logger.error("PayPal: no se pudo devolver la captura %s", captura)
        return False
    return True


def _absoluta(endpoint, **valores):
    base = current_app.config.get("URL_PUBLICA")
    if base:
        return base.rstrip("/") + url_for(endpoint, **valores)
    return url_for(endpoint, _external=True, **valores)


def _token_de_acceso():
    with _candado:
        if _token["valor"] and _token["vence"] > time.monotonic():
            return _token["valor"]
    config = current_app.config
    credencial = base64.b64encode(
        f"{config['PAYPAL_CLIENTE_ID']}:{config['PAYPAL_SECRETO']}".encode()).decode()
    pedido = urllib.request.Request(  # noqa: S310 (la URL sale de BASES: https fijo)
        BASES[modo()] + "/v1/oauth2/token", data=b"grant_type=client_credentials", method="POST",
        headers={"Authorization": f"Basic {credencial}", "Accept": "application/json",
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as respuesta:  # noqa: S310
            datos = json.loads(respuesta.read(100_000).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise PagoNoDisponible(f"token: {error!r}") from error
    with _candado:
        _token["valor"] = datos["access_token"]
        _token["vence"] = time.monotonic() + int(datos.get("expires_in", 300)) - 60
        return _token["valor"]


def _pedir(metodo, ruta, cuerpo=None, cabeceras=None):
    pedido = urllib.request.Request(  # noqa: S310 (la URL sale de BASES: https fijo)
        BASES[modo()] + ruta, method=metodo,
        data=None if cuerpo is None else json.dumps(cuerpo).encode("utf-8"),
        headers={"Authorization": f"Bearer {_token_de_acceso()}",
                 "Content-Type": "application/json", "Accept": "application/json",
                 "Prefer": "return=representation", **(cabeceras or {})})
    try:
        with urllib.request.urlopen(pedido, timeout=20) as respuesta:  # noqa: S310
            return json.loads(respuesta.read(500_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        # Solo el código y el nombre del error de PayPal (nunca datos del pagador)
        try:
            nombre = json.loads(error.read(20_000).decode("utf-8")).get("name", "")
        except (ValueError, OSError):
            nombre = ""
        raise PagoNoDisponible(f"HTTP {error.code} {nombre}") from error
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise PagoNoDisponible(repr(error)) from error
