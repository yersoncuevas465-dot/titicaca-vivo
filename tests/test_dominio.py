"""v2.17 (D-129): con dominio propio, las otras direcciones (la de Railway, www.) mandan a él, a
la misma página. Sin la variable (la PC, Render) no cambia nada.
"""

from app import crear_app
from app.config import ConfigPruebas
from app.servicios import dominio

RAILWAY = "https://titicaca-vivo-production.up.railway.app"


class ConDominio(ConfigPruebas):
    DOMINIO_PRINCIPAL = "https://TiticacaVivo.example/"          # se normaliza
    URL_PUBLICA = ""


def _cliente():
    return crear_app(ConDominio).test_client()


def test_do01_la_direccion_de_railway_manda_al_dominio_a_la_misma_pagina():
    respuesta = _cliente().get("/salidas?fecha=2026-12-01", base_url=RAILWAY)
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"] == "https://titicacavivo.example/salidas?fecha=2026-12-01"


def test_do02_en_el_dominio_no_redirige_y_www_manda_al_principal():
    cliente = _cliente()
    assert cliente.get("/", base_url="https://titicacavivo.example").status_code == 200
    www = cliente.get("/comunidades", base_url="https://www.titicacavivo.example")
    assert www.status_code == 302
    assert www.headers["Location"] == "https://titicacavivo.example/comunidades"


def test_do03_ni_salud_ni_un_formulario_enviado_se_redirigen():
    cliente = _cliente()
    assert cliente.get("/salud", base_url=RAILWAY).status_code == 200
    assert cliente.post("/mi-reserva", base_url=RAILWAY).status_code != 302   # no se pierde nada


def test_do04_el_destino_sale_de_la_configuracion_nunca_de_la_peticion():
    respuesta = _cliente().get("/", base_url="https://sitio-malo.example")
    assert respuesta.headers["Location"] == "https://titicacavivo.example/"


def test_do05_los_enlaces_llevan_el_dominio_y_sin_la_variable_no_cambia_nada():
    app = crear_app(ConDominio)
    assert app.config["DOMINIO_PRINCIPAL"] == "titicacavivo.example"
    assert app.config["URL_PUBLICA"] == "https://titicacavivo.example"  # QR, correos y WhatsApp
    sin_dominio = crear_app(ConfigPruebas).test_client()
    assert sin_dominio.get("/", base_url=RAILWAY).status_code == 200
    assert dominio.normalizar(" HTTP://www.Ejemplo.com/ruta ") == "www.ejemplo.com"
