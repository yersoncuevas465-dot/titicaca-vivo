"""v2.17 (D-130): el correo por una API HTTPS (Resend o Brevo), porque Render y Railway no dejan
salir el correo por SMTP en sus planes baratos, y el boleto en PDF adjunto. Se prueba sin salir a
internet: se mira el pedido que se mandaría.
"""

import base64
import json
import urllib.error

import pytest

from app.servicios import correo

BOLETO = ("boleto-TV-PRUE.pdf", b"%PDF-1.4 prueba", "application/pdf")


@pytest.fixture
def pedidos(app, monkeypatch):
    """Lo que se le pediría a la API, sin mandarlo: [urllib.request.Request]."""
    hechos = []

    class Respuesta:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, *_):
            return b'{"id": "123"}'

    def abrir(pedido, timeout):
        hechos.append(pedido)
        return Respuesta()

    monkeypatch.setattr(correo.urllib.request, "urlopen", abrir)
    for clave, valor in {"CORREO_SIMULAR": False, "CORREO_API_CLAVE": "clave-de-prueba",
                         "CORREO_REMITENTE": "Titicaca Vivo <reservas@titicacavivo.example>"}.items():
        monkeypatch.setitem(app.config, clave, valor)
    return hechos


def test_ca01_con_resend_el_boleto_va_adjunto(app, pedidos, monkeypatch):
    monkeypatch.setitem(app.config, "CORREO_API", "resend")
    with app.app_context():
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola", [BOLETO]) == correo.ENVIADO
    [pedido] = pedidos
    assert pedido.full_url == "https://api.resend.com/emails" and pedido.get_method() == "POST"
    assert pedido.get_header("Authorization") == "Bearer clave-de-prueba"
    cuerpo = json.loads(pedido.data)
    assert cuerpo["from"] == "Titicaca Vivo <reservas@titicacavivo.example>"
    assert cuerpo["to"] == ["rosa@example.com"] and cuerpo["text"] == "Hola"
    [adjunto] = cuerpo["attachments"]
    assert adjunto["filename"] == "boleto-TV-PRUE.pdf"
    assert base64.b64decode(adjunto["content"]) == b"%PDF-1.4 prueba"


def test_ca02_con_brevo(app, pedidos, monkeypatch):
    monkeypatch.setitem(app.config, "CORREO_API", "brevo")
    with app.app_context():
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola", [BOLETO]) == correo.ENVIADO
    [pedido] = pedidos
    assert pedido.full_url == "https://api.brevo.com/v3/smtp/email"
    assert pedido.get_header("Api-key") == "clave-de-prueba"
    cuerpo = json.loads(pedido.data)
    assert cuerpo["sender"] == {"name": "Titicaca Vivo", "email": "reservas@titicacavivo.example"}
    assert cuerpo["to"] == [{"email": "rosa@example.com"}] and cuerpo["textContent"] == "Hola"
    assert cuerpo["attachment"][0]["name"] == "boleto-TV-PRUE.pdf"


def test_ca03_si_la_api_falla_no_rompe_nada_ni_escribe_la_clave(app, monkeypatch, caplog):
    def falla(pedido, timeout):
        raise urllib.error.HTTPError(pedido.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(correo.urllib.request, "urlopen", falla)
    for clave, valor in {"CORREO_SIMULAR": False, "CORREO_API": "resend",
                         "CORREO_API_CLAVE": "clave-secreta-123"}.items():
        monkeypatch.setitem(app.config, clave, valor)
    with app.app_context():
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola") == correo.FALLO
        monkeypatch.setitem(app.config, "CORREO_API", "otra")             # una API que no existe
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola") == correo.FALLO
    assert "clave-secreta-123" not in caplog.text and "rosa@example.com" not in caplog.text


def test_ca04_simulado_avisa_que_lleva_el_boleto(app, capsys):
    with app.app_context():
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola", [BOLETO]) == correo.SIMULADO
    assert "Adjunto: boleto-TV-PRUE.pdf (1 KB)" in capsys.readouterr().out


def test_ca05_por_smtp_en_la_pc_el_boleto_tambien_va_adjunto(app, monkeypatch):
    enviados = []

    class SmtpFalso:
        def __init__(self, *_, **__):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def starttls(self, **_):
            pass

        def login(self, *_):
            pass

        def send_message(self, mensaje):
            enviados.append(mensaje)

    monkeypatch.setattr(correo.smtplib, "SMTP", SmtpFalso)
    monkeypatch.setitem(app.config, "CORREO_SIMULAR", False)
    monkeypatch.setitem(app.config, "CORREO_API", "")
    with app.app_context():
        assert correo.enviar("rosa@example.com", "Tu reserva", "Hola", [BOLETO]) == correo.ENVIADO
    [mensaje] = enviados
    [adjunto] = list(mensaje.iter_attachments())
    assert adjunto.get_filename() == "boleto-TV-PRUE.pdf"
    assert adjunto.get_content() == b"%PDF-1.4 prueba"


def test_ca06_las_respuestas_del_turista_llegan_a_la_agencia(app, pedidos, monkeypatch):
    # v2.18 (D-131): el remitente (reservas@...) no tiene buzón; la respuesta va a la agencia.
    monkeypatch.setitem(app.config, "CORREO_RESPONDER_A", "agencia@example.com")
    for api, campo, esperado in (("resend", "reply_to", ["agencia@example.com"]),
                                 ("brevo", "replyTo", {"email": "agencia@example.com"})):
        monkeypatch.setitem(app.config, "CORREO_API", api)
        with app.app_context():
            correo.enviar("rosa@example.com", "Tu reserva", "Hola")
        assert json.loads(pedidos[-1].data)[campo] == esperado
    # Sin CORREO_RESPONDER_A vale el correo de la agencia; sin ninguno de los dos, no va.
    monkeypatch.setitem(app.config, "CORREO_RESPONDER_A", "")
    monkeypatch.setitem(app.config, "AGENCIA_CORREO", "contacto@example.com")
    with app.app_context():
        correo.enviar("rosa@example.com", "Tu reserva", "Hola")
        assert json.loads(pedidos[-1].data)["replyTo"] == {"email": "contacto@example.com"}
        monkeypatch.setitem(app.config, "AGENCIA_CORREO", "")
        correo.enviar("rosa@example.com", "Tu reserva", "Hola")
    assert "replyTo" not in json.loads(pedidos[-1].data)
