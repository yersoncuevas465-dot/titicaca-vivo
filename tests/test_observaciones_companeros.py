"""v2.21 · Las observaciones de los compañeros de otros grupos (2 al 4 de diciembre de 2026).

Una prueba (o dos) por observación; docs/observaciones-companeros.md dice quién la hizo, qué se
cambió y dónde verlo. Las de la interfaz (menú, portada, cursor, transición) están en
test_frente.py y las del DNI en test_apis.py.
"""

import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.modelos import ErrorNegocio, reprogramacion, salida, validacion
from app.modelos import reserva as modelo_reserva
from app.servicios import textos_en, textos_fr, textos_pt, whatsapp_api
from tests.conftest import consultar_valor, reservar_en, token_csrf
from tests.test_avisos_turista import correos  # noqa: F401 (fixture: los correos que salen)
from tests.test_rutas_reservas import reservar

RAIZ = Path(__file__).resolve().parent.parent


def test_ob01_la_barra_de_dias_cuenta_solo_la_ruta_elegida(app):
    """Mamani E.: «Hoy: 3 salidas» contaba todas las rutas aunque se eligiera una."""
    with app.app_context():
        de_la_ruta = salida.dias_con_salidas(7, "URO-AMA-TAQ")
        todas = salida.dias_con_salidas(7)
    for fila in de_la_ruta:
        assert fila["salidas"] == consultar_valor(
            app, "SELECT COUNT(*) AS n FROM salida s JOIN ruta r ON r.id = s.ruta_id "
                 "WHERE r.codigo = 'URO-AMA-TAQ' AND s.estado <> 'cancelada' "
                 "AND DATE(s.fecha_hora_zarpe) = %s", (fila["dia"],))
    assert sum(f["salidas"] for f in de_la_ruta) < sum(f["salidas"] for f in todas)


def test_ob02_la_salida_que_ya_volvio_dice_finalizada_y_no_muestra_lugares(cliente):
    """Flores J.: los viajes que ya zarparon seguían mostrando lugares libres."""
    html = cliente.get("/salidas/2").get_data(True)
    assert "insignia--finalizada" in html and "Finalizada" in html
    assert "Esta salida ya terminó" in html
    assert "lugares ocupados" not in html and 'class="asientos"' not in html


def test_ob03_la_ruta_con_alerta_naranja_lo_dice_en_su_tarjeta(cliente):
    """Butrón: «Uros, Amantaní y Taquile» se ofrecía normal con una alerta naranja."""
    html = cliente.get("/").get_data(True)
    tarjeta = html.split(">Uros, Amantaní y Taquile</a>", 1)[1].split("</li>", 1)[0]
    assert "Suspendida por oleaje" in tarjeta or "Alerta naranja por oleaje" in tarjeta
    # y la salida suspendida de mañana dice por qué
    manana = (datetime.now() + timedelta(days=1)).date().isoformat()
    assert "Suspendida por oleaje" in cliente.get(f"/salidas?fecha={manana}").get_data(True)


def test_ob04_cada_alerta_enlaza_a_su_aviso_oficial(cliente):
    """Flores J.: SENAMHI aparecía como fuente, pero sin enlace al aviso."""
    html = cliente.get("/alertas").get_data(True)
    assert 'href="https://www.senamhi.gob.pe/?p=aviso-meteorologico"' in html
    assert 'href="https://www.dicapi.mil.pe/"' in html


def test_ob05_precios_claros_con_lo_que_incluye_cada_ruta(cliente):
    """Callohuanca: mostrar el precio de cada experiencia y qué servicios incluye."""
    experiencias = cliente.get("/experiencias").get_data(True)
    assert "Precios y qué incluye cada ruta" in experiencias
    assert experiencias.count('class="tarjeta precio-ruta"') == 5
    assert "Almuerzo comunitario en Taquile" in experiencias and "Se paga aparte" in experiencias
    salida_taquile = cliente.get("/salidas/10").get_data(True)
    assert "El precio incluye" in salida_taquile


def test_ob06_el_menor_de_3_anios_viaja_gratis_pero_con_un_adulto(app, cliente, salida_prueba):
    """Flores J.: la tabla de precios no decía la tarifa de los menores de 3 años."""
    html = cliente.get("/salidas/10").get_data(True)
    assert "Menor de 3 años" in html and "Gratis" in html and "viajan gratis con un adulto" in html
    infante = consultar_valor(app, "SELECT id FROM tipo_pasajero WHERE codigo = 'infante'")
    bebe = modelo_reserva.Persona("Ana", "Prueba", "DNI", "79990001", "PE", infante)
    solo_bebe = modelo_reserva.Solicitud(salida_prueba(), bebe, "987654321", None, False, "muelle",
                                         [bebe])
    with app.test_request_context(), pytest.raises(ErrorNegocio, match="con un adulto"):
        modelo_reserva.crear(solo_bebe, modelo_reserva.generar_token())


def test_ob07_el_boton_consultar_lleva_al_whatsapp_de_quien_vende(app, cliente, monkeypatch):
    """Flores J.: no había cómo preguntar si el producto seguía disponible."""
    producto_id = consultar_valor(app, "SELECT MIN(id) FROM producto WHERE estado = 'publicado'")
    assert cliente.get(f"/productos/{producto_id}/consultar").headers["Location"] == "/contacto"
    monkeypatch.setitem(app.config, "AGENCIA_WHATSAPP", "987654321")
    destino = cliente.get(f"/productos/{producto_id}/consultar").headers["Location"]
    assert destino.startswith("https://wa.me/51987654321?text=")
    assert "Consultar disponibilidad" in cliente.get("/productos").get_data(True)


def test_ob08_el_correo_se_revisa_con_una_regla_estricta_igual_en_el_navegador():
    """Flores A.: «.@nasjdn.com» pasaba. La misma regla en el servidor y en js/app.js."""
    for malo in (".@nasjdn.com", "a.@x.com", "a..b@x.com", "ana@correo", "ana@-x.com"):
        assert not validacion.PATRON_CORREO.match(malo), malo
    for bueno in ("rosa.quispe@gmail.com", "o'brien@mail.ie", "x+y@sub.dominio.pe"):
        assert validacion.PATRON_CORREO.match(bueno), bueno
    js = (RAIZ / "app" / "estaticos" / "js" / "app.js").read_text(encoding="utf-8")
    assert re.search(r"const PATRON_CORREO = /(.+)/;", js).group(1) == validacion.PATRON_CORREO.pattern
    assert modelo_reserva.PATRON_CORREO is validacion.PATRON_CORREO


def test_ob09_el_codigo_perdido_llega_al_correo_sin_decir_si_hay_reservas(app, cliente, correos):  # noqa: F811
    """Flores J.: recuperar el código de reserva con el correo o el celular."""
    correo = consultar_valor(
        app, "SELECT t.correo FROM turista t JOIN reserva r ON r.turista_id = t.id "
             "JOIN salida s ON s.id = r.salida_id WHERE t.correo IS NOT NULL "
             "AND r.estado <> 'vencida' AND s.fecha_hora_zarpe >= NOW() - INTERVAL 30 DAY LIMIT 1")
    for escrito, llegan in ((correo, 1), ("nadie@correo.example", 0)):
        antes = len(correos)
        pagina = cliente.get("/mi-reserva/olvide")
        respuesta = cliente.post("/mi-reserva/olvide", data={"csrf_token": token_csrf(pagina),
                                                             "contacto": escrito})
        assert respuesta.status_code == 303 and respuesta.headers["Location"] == "/mi-reserva"
        assert len(correos) - antes == llegan
    assert re.search(r"TV-[A-Z2-9]{4}", correos[-1][2])


def test_ob10_cedula_de_otro_pais_si_y_dni_solo_para_peruanos(app):
    """Cusihuamán: «cuando pongo una cédula de extranjería no la reconoce, solo DNI»."""
    def errores(tipo, numero, pais):
        titular = modelo_reserva.Persona("Ana", "Ríos", tipo, numero, pais, 2)
        with app.test_request_context():
            try:
                modelo_reserva.validar(modelo_reserva.Solicitud(1, titular, "+573001234567", None,
                                                                True, "muelle"))
            except Exception as error:      # noqa: BLE001 (ErrorValidacion con los errores)
                return error.errores
        return {}
    assert errores("CEDULA", "1020304050", "CO") == {}
    assert errores("CE", "00123456789", "VE") == {}
    assert "titular_tipo_documento" in errores("DNI", "12345678", "FR")
    assert "titular_tipo_documento" in errores("CEDULA", "1020304050", "PE")


def test_ob11_la_devolucion_tiene_plazo(app):
    """Rosas y Ccora: definir un período máximo para las devoluciones."""
    with app.app_context():
        reserva = {"salida_estado": "suspendida", "estado": "pagada", "vigente": None}
        dias = app.config["DIAS_PEDIR_DEVOLUCION"]
        assert reprogramacion.puede({**reserva, "fecha_hora_zarpe": datetime.now()})
        tarde = datetime.now() - timedelta(days=dias + 2)
        assert not reprogramacion.puede({**reserva, "fecha_hora_zarpe": tarde})
        pedida = datetime(2026, 12, 1, 10, 0)
        assert reprogramacion.plazo_para_devolver(pedida) == pedida + timedelta(
            days=app.config["DIAS_DEVOLVER"])


def test_ob12_pago_universal_con_tarjeta_o_paypal_se_verifica_solo(app, cliente, salida_prueba,
                                                                    monkeypatch, correos):  # noqa: F811
    """Rosas, Ccora, Mamani R., Pérez y Gómez: un pago universal y automático."""
    monkeypatch.setitem(app.config, "PAYPAL_MODO", "simulado")       # la pasarela de práctica
    respuesta = reservar(cliente, salida_prueba(), metodo="paypal")
    codigo = respuesta.headers["Location"].rsplit("/", 1)[1]
    pagina = cliente.get(f"/reservas/{codigo}")
    assert "Pagar con tarjeta o PayPal" in pagina.get_data(True)
    ida = cliente.post(f"/reservas/{codigo}/paypal", data={"csrf_token": token_csrf(pagina)})
    assert ida.status_code == 303 and "/paypal/simulado?token=SIM" in ida.headers["Location"]
    orden = ida.headers["Location"].split("token=", 1)[1]
    vuelta = cliente.get(f"/reservas/{codigo}/paypal/volver?token={orden}")
    assert vuelta.status_code == 303
    assert consultar_valor(app, "SELECT estado FROM reserva WHERE codigo = %s", (codigo,)) == "pagada"
    assert consultar_valor(app, "SELECT COUNT(*) FROM pago p JOIN reserva r ON r.id = p.reserva_id "
                                "WHERE r.codigo = %s AND p.metodo = 'paypal' "
                                "AND p.estado = 'verificado'", (codigo,)) == 1
    # Volver dos veces no cobra ni registra dos veces
    cliente.get(f"/reservas/{codigo}/paypal/volver?token={orden}")
    assert consultar_valor(app, "SELECT COUNT(*) FROM pago p JOIN reserva r ON r.id = p.reserva_id "
                                "WHERE r.codigo = %s", (codigo,)) == 1
    # En internet la pasarela de práctica no existe
    monkeypatch.setitem(app.config, "ENTORNO", "produccion")
    assert cliente.get(f"/reservas/{codigo}/paypal/simulado?token={orden}").status_code == 404


def test_ob13_el_servidor_manda_la_reserva_por_whatsapp(app, salida_prueba, monkeypatch, correos):  # noqa: F811
    """Flores C.: el sistema debe enviar los datos y el comprobante por WhatsApp, solo."""
    enviados = []
    monkeypatch.setattr(whatsapp_api, "enviar", lambda telefono, texto, documento=None:
                        enviados.append((telefono, texto, documento)))
    from app.servicios import avisos
    codigo = reservar_en(app, salida_prueba(), metodo="muelle")
    with app.test_request_context():
        avisos.reserva_registrada(codigo)
    assert enviados and codigo in enviados[0][1]
    assert enviados[0][2][0] == f"boleto-{codigo}.pdf"                # confirmada: va su boleto
    monkeypatch.setitem(app.config, "ENTORNO", "produccion")         # simulado, en internet no
    with app.test_request_context():
        assert not whatsapp_api.disponible()


def test_ob14_mas_idiomas_frances_y_portugues(cliente):
    """Mamani R.: agregar más idiomas, no todos hablan inglés."""
    cliente.get("/idioma/fr")
    html = cliente.get("/salidas").get_data(True)
    assert '<html lang="fr">' in html and "Départs" in html
    assert any(mes in html for mes in ("janvier", "février", "mars", "avril", "mai", "juin",
                                       "juillet", "août", "septembre", "octobre", "novembre",
                                       "décembre"))
    cliente.get("/idioma/pt")
    assert "Saídas de hoje" in cliente.get("/").get_data(True)
    assert cliente.get("/idioma/xx").status_code == 404


@pytest.mark.parametrize("diccionario", [textos_fr.FR, textos_pt.PT])
def test_ob15_cada_traduccion_nueva_es_de_un_texto_que_existe_y_conserva_sus_marcas(diccionario):
    for clave, traducido in diccionario.items():
        assert clave in textos_en.EN, clave
        assert set(re.findall(r"\{\w+\}", clave)) == set(re.findall(r"\{\w+\}", traducido)), clave


@pytest.mark.parametrize(("diccionario", "patrones"),
                         [(textos_fr.FR, textos_fr.PATRONES), (textos_pt.PT, textos_pt.PATRONES)],
                         ids=["frances", "portugues"])
def test_ob15_frances_y_portugues_estan_completos_con_las_marcas_del_ingles(diccionario, patrones):
    """v2.22: el francés y el portugués tienen todas las frases del inglés, cada una con las mismas
    {marcas}, y los mismos patrones con los mismos {0}, {1}: ya nada les sale en inglés."""
    marcas = re.compile(r"\{\w*\}")
    assert sorted(set(textos_en.EN) - set(diccionario)) == []
    assert sorted(set(diccionario) - set(textos_en.EN)) == []
    for clave, ingles in textos_en.EN.items():
        assert set(marcas.findall(diccionario[clave])) == set(marcas.findall(ingles)), clave
    assert [p.pattern for p, _ in patrones] == [p.pattern for p, _ in textos_en.PATRONES]
    for (patron, plantilla), (_, ingles) in zip(patrones, textos_en.PATRONES, strict=True):
        assert set(marcas.findall(plantilla)) == set(marcas.findall(ingles)), patron.pattern
