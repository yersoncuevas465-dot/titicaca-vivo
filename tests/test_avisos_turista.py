"""v2.16 (D-128): el turista recibe su reserva sin volver a la página. Le llega un correo al
reservar y otro cuando la agencia verifica su pago, puede mandársela por WhatsApp y ve el QR de
Yape o Plin apenas reserva. Los dos correos salen en el idioma en que reservó y sin el documento
ni el teléfono (D-73).
"""

import html
import re
import threading
from urllib.parse import unquote

import pytest

from app.servicios import correo, qr_cobro
from tests.conftest import (
    consultar_valor,
    ejecutar_y_confirmar,
    iniciar_sesion,
    reservar_en,
    token_csrf,
)
from tests.test_cobro_qr import _admin, _png, _subir
from tests.test_rutas_reservas import datos_validos, formulario

CORREO = "rosa.quispe@example.com"


@pytest.fixture
def correos(monkeypatch):
    """Los correos que salen, en vez de escribirlos en la consola: [(destino, asunto, texto)].
    Los adjuntos de cada uno quedan en correos.adjuntos (v2.17: el boleto en PDF)."""

    class Enviados(list):
        pass

    enviados = Enviados()
    enviados.adjuntos = []

    def guardar(destino, asunto, texto, adjuntos=()):
        enviados.append((destino, asunto, texto))
        enviados.adjuntos.append(list(adjuntos))
        return correo.SIMULADO

    monkeypatch.setattr(correo, "enviar", guardar)
    return enviados


def _reservar(cliente, salida_id, metodo="yape", correo_titular=CORREO):
    """Reserva por la página (como el turista). Devuelve el código y lo que se envió."""
    _, csrf, token = formulario(cliente, salida_id)
    datos = datos_validos(csrf, token, metodo=metodo) | {"correo": correo_titular}
    respuesta = cliente.post(f"/salidas/{salida_id}/reservar", data=datos)
    assert respuesta.status_code == 303, respuesta.get_data(True)[:400]
    return respuesta.headers["Location"].rsplit("/", 1)[1], datos


def _enlace_whatsapp(pagina):
    """El texto del botón «Enviar por WhatsApp» (wa.me sin número: el turista elige a quién)."""
    encontrado = re.search(r'href="https://wa\.me/\?text=([^"]+)"', pagina)
    return unquote(html.unescape(encontrado.group(1))) if encontrado else None


def test_av01_al_reservar_llega_un_correo_con_el_codigo_el_pago_y_el_enlace(cliente, salida_prueba,
                                                                            correos):
    salida_id = salida_prueba()
    codigo, datos = _reservar(cliente, salida_id)
    assert len(correos) == 1
    destino, asunto, texto = correos[0]
    assert destino == CORREO and asunto == f"Titicaca Vivo · Tu reserva {codigo}"
    assert texto.startswith("Hola, Lucía:") and f"Tu reserva {codigo} quedó registrada." in texto
    assert "Viaje: Islas flotantes de los Uros" in texto and "Pasajeros: 1 · Total: S/" in texto
    assert "Falta tu pago:" in texto and "por Yape." in texto and "Guardamos tu lugar hasta el" in texto
    assert re.search(rf"^https?://\S+/mi-reserva\?codigo={codigo}$", texto, re.M)
    assert datos["titular_numero_documento"] not in texto and datos["telefono"] not in texto  # D-73
    assert correos.adjuntos[0] == [] and "adjuntamos" not in texto   # sin pagar, aún sin boleto
    # El mismo envío otra vez (doble clic): ni otra reserva ni otro correo.
    otra_vez = cliente.post(f"/salidas/{salida_id}/reservar", data=datos)
    assert otra_vez.headers["Location"].endswith(f"/reservas/{codigo}") and len(correos) == 1


def test_av02_sin_correo_no_se_manda_nada_y_en_el_muelle_se_paga_al_subir(cliente, salida_prueba,
                                                                          correos):
    _reservar(cliente, salida_prueba(), correo_titular="")
    assert correos == []
    codigo, _ = _reservar(cliente, salida_prueba(dias=21), metodo="muelle")
    texto = correos[0][2]
    assert "en el muelle, antes de subir a la lancha." in texto and "Falta tu pago" not in texto
    assert f"/mi-reserva?codigo={codigo}" in texto
    # v2.17: queda confirmada, así que ya lleva su boleto en PDF.
    assert "Te adjuntamos tu boleto en PDF" in texto
    [(nombre, contenido, tipo)] = correos.adjuntos[0]
    assert nombre == f"boleto-{codigo}.pdf" and tipo == "application/pdf"
    assert contenido.startswith(b"%PDF")


def test_av03_en_ingles_el_correo_sale_en_ingles(cliente, salida_prueba, correos):
    cliente.get("/idioma/en")
    codigo, _ = _reservar(cliente, salida_prueba())
    _, asunto, texto = correos[0]
    assert asunto == f"Titicaca Vivo · Your booking {codigo}"
    assert texto.startswith("Hello Lucía,") and "Departure:" in texto and "Your payment is pending" in texto
    assert "Hola" not in texto and "Viaje" not in texto


def test_av04_al_verificar_el_pago_llega_el_boleto_en_el_idioma_del_turista(app, salida_prueba,
                                                                           correos):
    from app.modelos import reserva

    turista = app.test_client()
    turista.get("/idioma/en")
    codigo, _ = _reservar(turista, salida_prueba(ruta_id=3))           # con noche en Amantaní
    total = consultar_valor(app, "SELECT total FROM reserva WHERE codigo = %s", (codigo,))
    with app.app_context():
        reserva.reportar_pago(codigo, "yape", total, f"YAPE-AV04-{codigo[3:]}")
    pago_id = consultar_valor(app, "SELECT p.id FROM pago p JOIN reserva r ON r.id = p.reserva_id "
                                   "WHERE r.codigo = %s", (codigo,))
    operador = app.test_client()
    iniciar_sesion(operador, "operador")
    csrf = token_csrf(operador.get("/panel/pagos"))
    assert operador.post(f"/panel/pagos/{pago_id}/verificar", data={"csrf_token": csrf}).status_code == 303
    assert len(correos) == 2
    destino, asunto, texto = correos[1]
    assert destino == CORREO and asunto == f"Titicaca Vivo · Your booking {codigo} is paid"
    assert "We verified your payment" in texto and "you will stay with the" in texto
    assert re.search(rf"^https?://\S+/reservas/{codigo}/boleto$", texto, re.M)
    assert "Your ticket is attached as a PDF" in texto                 # v2.17: el boleto adjunto
    [(nombre, contenido, _)] = correos.adjuntos[1]
    assert nombre == f"boleto-{codigo}.pdf" and contenido.startswith(b"%PDF")
    assert "quedó PAGADA" in operador.get("/panel/pagos").get_data(True)   # el panel, en español


def test_av05_con_correo_de_verdad_el_envio_va_aparte_y_la_reserva_no_espera(app, salida_prueba,
                                                                            monkeypatch):
    from app.servicios import avisos

    codigo = reservar_en(app, salida_prueba(), metodo="yape")
    ejecutar_y_confirmar(app, "UPDATE turista t JOIN reserva r ON r.turista_id = t.id "
                              "SET t.correo = %s WHERE r.codigo = %s", (CORREO, codigo))
    hilos = []
    monkeypatch.setattr(correo, "enviar", lambda destino, asunto, texto, adjuntos=():
                        hilos.append(threading.current_thread().name))
    monkeypatch.setitem(app.config, "CORREO_SIMULAR", False)
    with app.test_request_context():
        hilo = avisos.reserva_registrada(codigo)
    assert hilo is not None
    hilo.join(10)
    assert hilos == ["correo-al-turista"]                            # no en el de la página


def test_av06_el_turista_se_manda_su_reserva_por_whatsapp(app, cliente, salida_prueba, correos):
    codigo, datos = _reservar(cliente, salida_prueba())
    texto = _enlace_whatsapp(cliente.get(f"/reservas/{codigo}").get_data(True))
    assert texto.startswith(f"Mi reserva en Titicaca Vivo: {codigo} · Islas flotantes de los Uros")
    assert re.search(rf"\nhttps?://\S+/reservas/{codigo}$", texto)
    assert datos["titular_numero_documento"] not in texto and datos["telefono"] not in texto
    # Quien solo tiene el enlace (sin identificarse) no ve el botón.
    assert _enlace_whatsapp(app.test_client().get(f"/reservas/{codigo}").get_data(True)) is None
    cliente.get("/idioma/en")
    texto = _enlace_whatsapp(cliente.get(f"/reservas/{codigo}").get_data(True))
    assert texto.startswith(f"My booking with Titicaca Vivo: {codigo}")


def test_av07_el_qr_de_yape_sale_apenas_reserva(app, salida_prueba, correos):
    assert _subir(_admin(app), "yape", _png()).status_code == 303
    try:
        turista = app.test_client()
        codigo, _ = _reservar(turista, salida_prueba())
        pagina = turista.get(f"/reservas/{codigo}").get_data(True)
        assert 'src="/cobro/qr/yape"' in pagina and "Escanéalo con Yape" in pagina
        assert "En tu reserva está el QR de Yape para pagar escaneándolo." in correos[0][2]
        # Con Plin, sin QR subido: ni imagen rota ni la frase en el correo.
        codigo_plin, _ = _reservar(turista, salida_prueba(dias=21), metodo="plin")
        assert "/cobro/qr/" not in turista.get(f"/reservas/{codigo_plin}").get_data(True)
        assert "QR" not in correos[1][2]
    finally:
        with app.app_context():
            qr_cobro.borrar("yape")
