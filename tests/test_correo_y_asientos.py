"""v2.20 (D-133): el titular se manda su reserva al correo desde su página («Enviar a mi correo»)
y cada salida muestra los lugares de su lancha como en una sala de cine, libres y ocupados.

El correo sale solo al que la reserva ya tiene guardado: el formulario no lleva ninguno, así la
página no sirve para escribirle a cualquiera. Y hay un límite por reserva (3 por hora).
"""

import re

import pytest

from app.servicios import correo
from tests.conftest import consultar_valor, iniciar_sesion, reservar_en, token_csrf
from tests.test_avisos_turista import CORREO, _reservar


@pytest.fixture
def correos(monkeypatch):
    """Los correos que salen: [(destino, asunto, texto)]; los adjuntos, en correos.adjuntos."""

    class Enviados(list):
        pass

    enviados = Enviados()
    enviados.adjuntos = []

    def guardar(destino, asunto, texto, adjuntos=()):
        enviados.append((destino, asunto, texto))
        enviados.adjuntos.append([nombre for nombre, *_ in adjuntos])
        return correo.SIMULADO

    monkeypatch.setattr(correo, "enviar", guardar)
    return enviados


def _mandar(cliente, codigo, **extra):
    """Aprieta «Enviar a mi correo». El token CSRF es el de la sesión: sale de «Mi reserva», que
    siempre tiene formulario (la reserva sin correo no lo tiene)."""
    token = token_csrf(cliente.get("/mi-reserva"))
    return cliente.post(f"/reservas/{codigo}/correo", data={"csrf_token": token, **extra})


# --- «Enviar a mi correo» ------------------------------------------------------------------------

def test_rc01_se_manda_al_correo_guardado_aunque_pidan_otro(app, cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba())          # con Yape: falta pagar
    pagina = cliente.get(f"/reservas/{codigo}").get_data(True)
    assert f'action="/reservas/{codigo}/correo"' in pagina and ">Enviar a mi correo</button>" in pagina
    respuesta = _mandar(cliente, codigo, correo="otra.persona@example.com")
    assert respuesta.status_code == 303 and respuesta.headers["Location"].endswith(f"/reservas/{codigo}")
    assert len(correos) == 2                                   # el de la reserva y este
    destino, asunto, texto = correos[1]
    assert destino == CORREO and asunto == f"Titicaca Vivo · Tu reserva {codigo}"
    assert f"Te enviamos tu reserva {codigo}, como lo pediste." in texto
    assert "Falta tu pago:" in texto and f"/mi-reserva?codigo={codigo}" in texto
    aviso = cliente.get(f"/reservas/{codigo}").get_data(True)
    assert f"Te enviamos tu reserva a {CORREO}." in aviso
    # Queda en la bitácora (RN-14), como turista (sin usuario) y con su IP
    assert consultar_valor(app, "SELECT COUNT(*) FROM bitacora WHERE accion = 'reserva_por_correo' "
                                "AND usuario_id IS NULL AND ip IS NOT NULL AND detalle LIKE %s",
                           (f"%{codigo}%",)) == 1


def test_rc02_confirmada_lleva_el_boleto_en_pdf(cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba(dias=21), metodo="muelle")
    _mandar(cliente, codigo)
    assert correos.adjuntos[-1] == [f"boleto-{codigo}.pdf"]
    assert "Pagas S/" in correos[-1][2] and "en el muelle" in correos[-1][2]


def test_rc03_sin_identificarse_no_hay_boton_ni_correo(app, cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba())
    otro = app.test_client()                                  # no puso el código ni el documento
    assert "Enviar a mi correo" not in otro.get(f"/reservas/{codigo}").get_data(True)
    token = token_csrf(otro.get("/mi-reserva"))
    respuesta = otro.post(f"/reservas/{codigo}/correo", data={"csrf_token": token})
    assert respuesta.status_code == 302 and "/mi-reserva?codigo=" in respuesta.headers["Location"]
    assert len(correos) == 1                                   # solo el de la reserva


def test_rc04_sin_correo_guardado_no_hay_boton(cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba(), correo_titular="")
    assert "Enviar a mi correo" not in cliente.get(f"/reservas/{codigo}").get_data(True)
    respuesta = _mandar(cliente, codigo)
    assert respuesta.status_code == 303 and correos == []
    assert "Esta reserva no se puede enviar por correo." in cliente.get(f"/reservas/{codigo}").get_data(True)


def test_rc05_sin_token_csrf_no_se_manda(cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba())
    assert cliente.post(f"/reservas/{codigo}/correo").status_code == 400 and len(correos) == 1


def test_rc06_el_limite_es_por_reserva(cliente, salida_prueba, correos):
    codigo, _ = _reservar(cliente, salida_prueba())
    for _ in range(3):
        assert _mandar(cliente, codigo).status_code == 303
    assert _mandar(cliente, codigo).status_code == 429         # el cuarto en la misma hora, no
    assert len(correos) == 4                                   # el de la reserva y 3 pedidos
    otro_codigo, _ = _reservar(cliente, salida_prueba(dias=22))
    assert _mandar(cliente, otro_codigo).status_code == 303   # otra reserva tiene su propio límite


def test_rc07_en_ingles_el_boton_y_el_correo(cliente, salida_prueba, correos):
    cliente.get("/idioma/en")
    codigo, _ = _reservar(cliente, salida_prueba(), correo_titular="mike@example.com")
    assert ">Email it to me</button>" in cliente.get(f"/reservas/{codigo}").get_data(True)
    _mandar(cliente, codigo)
    assert correos[-1][0] == "mike@example.com"
    assert f"Here is your booking {codigo}, as you asked." in correos[-1][2]


# --- Los lugares de la lancha, como en una sala de cine -------------------------------------------

def _asientos(pagina):
    """(sillas, ocupadas, aria-label) del dibujo de la lancha."""
    dibujo = re.search(r'<svg class="asientos__lancha".*?</svg>', pagina, re.S).group(0)
    etiqueta = re.search(r'aria-label="([^"]+)"', dibujo).group(1)
    return dibujo.count('href="#asientos-silla"'), dibujo.count("asiento--ocupado"), etiqueta


def test_as01_la_salida_muestra_cada_lugar_libre_u_ocupado(app, cliente, salida_prueba):
    salida_id = salida_prueba(cupo=10)
    reservar_en(app, salida_id, acompanantes=2)               # 3 lugares
    pagina = cliente.get(f"/salidas/{salida_id}").get_data(True)
    assert _asientos(pagina) == (10, 3, "Lancha Kantuta: 3 de 10 lugares ocupados, 7 libres")
    assert ">Ocupado</span>" in pagina and ">Libre</span>" in pagina
    assert "Los asientos no van numerados: al subir eliges dónde sentarte." in pagina
    # Bancas de 4 con el pasillo al medio: 10 lugares son 3 bancas, y la lancha crece con ellas
    assert 'viewBox="0 0 176 170"' in pagina


def test_as02_llena_se_ve_toda_ocupada(app, cliente, salida_prueba):
    salida_id = salida_prueba(cupo=2)
    reservar_en(app, salida_id, acompanantes=1)
    sillas, ocupadas, _ = _asientos(cliente.get(f"/salidas/{salida_id}").get_data(True))
    assert sillas == ocupadas == 2


def test_as03_tambien_al_reservar_y_en_el_panel(app, cliente, salida_prueba):
    salida_id = salida_prueba(cupo=6)
    reservar_en(app, salida_id)
    assert _asientos(cliente.get(f"/salidas/{salida_id}/reservar").get_data(True))[:2] == (6, 1)
    iniciar_sesion(cliente, "operador")
    assert _asientos(cliente.get(f"/panel/salidas/{salida_id}/pasajeros").get_data(True))[:2] == (6, 1)


def test_as04_en_ingles(app, cliente, salida_prueba):
    salida_id = salida_prueba(cupo=4)
    cliente.get("/idioma/en")
    pagina = cliente.get(f"/salidas/{salida_id}").get_data(True)
    assert _asientos(pagina)[2] == "Boat Kantuta: 0 of 4 seats taken, 4 free"
    assert ">Bow</text>" in pagina and ">Taken</span>" in pagina and ">Free</span>" in pagina
