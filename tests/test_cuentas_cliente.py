"""Cuentas de cliente (v2.14, D-124): el turista se registra, entra, ve sus reservas y reserva
con sus datos ya escritos. Su sesión va aparte de la del personal: nunca llega al panel.

Qué reservas ve: las hechas con la cuenta abierta y, con el correo confirmado, las hechas antes
con ese correo. Sin confirmar no: cualquiera podría registrarse con el correo de otra persona.
"""

import itertools
import re

import pytest

from tests.conftest import actor, consultar_valor, ejecutar_y_confirmar, iniciar_sesion, token_csrf

CLAVE = "Totora-2026x"
CORREO = "ana.quispe@example.com"
_documentos = itertools.count(1)


def crear(cliente, correo=CORREO, **extra):
    pagina = cliente.get("/cuenta/crear")
    datos = {"csrf_token": token_csrf(pagina), "nombres": "Ana", "apellidos": "Quispe Mamani",
             "correo": correo, "clave": CLAVE, "repetir": CLAVE, "telefono": "951234567",
             "nacionalidad": "Perú", "acepta": "y", **extra}
    return cliente.post("/cuenta/crear", data=datos)


def entrar(cliente, correo=CORREO, clave=CLAVE):
    pagina = cliente.get("/cuenta/entrar")
    return cliente.post("/cuenta/entrar", data={"csrf_token": token_csrf(pagina), "correo": correo,
                                                "clave": clave})


def salir(cliente):
    return cliente.post("/cuenta/salir", data={"csrf_token": token_csrf(cliente.get("/cuenta"))})


def reservar(cliente, salida_id, correo=""):
    """GET del formulario (con lo que ya viene escrito) y POST de una reserva válida."""
    pagina = cliente.get(f"/salidas/{salida_id}/reservar")
    html = pagina.get_data(True)
    token = re.search(r'name="token_envio" type="hidden" value="([0-9a-f]{32})"', html).group(1)
    respuesta = cliente.post(f"/salidas/{salida_id}/reservar", data={
        "csrf_token": token_csrf(pagina), "token_envio": token,
        "titular_nombres": "Ana", "titular_apellidos": "Quispe Mamani",
        "titular_tipo_documento": "DNI", "titular_numero_documento": f"7995{next(_documentos):04d}",
        "titular_nacionalidad": "PE", "telefono": "951234567", "correo": correo,
        "titular_viaja": "y", "titular_tipo_pasajero_id": "1", "metodo_pago": "muelle",
        "declara_tarifas": "y"})
    assert respuesta.status_code == 303, respuesta.get_data(True)[:500]
    return html, respuesta.headers["Location"].rsplit("/", 1)[-1]


@pytest.fixture
def sin_cuentas(app):
    """Borra las cuentas que crea la prueba (@example.com); las 5 de la semilla quedan."""
    yield
    ejecutar_y_confirmar(app, "UPDATE reserva SET cliente_id = NULL WHERE cliente_id IN "
                              "(SELECT id FROM cliente WHERE correo LIKE '%%@example.com')")
    ejecutar_y_confirmar(app, "DELETE FROM cliente WHERE correo LIKE '%%@example.com'")


def test_cc01_crear_la_cuenta_abre_la_sesion_y_guarda_solo_el_hash(app, cliente, sin_cuentas):
    respuesta = crear(cliente)
    assert respuesta.status_code == 303 and respuesta.headers["Location"].endswith("/cuenta")
    pagina = cliente.get("/cuenta")
    html = pagina.get_data(True)
    assert "Hola, Ana" in html and 'href="/cuenta"' in html and "Confirma tu correo" in html
    assert pagina.headers["Cache-Control"] == "no-store"            # datos personales
    clave_guardada = consultar_valor(app, "SELECT hash_contrasena FROM cliente WHERE correo = %s", (CORREO,))
    assert clave_guardada.startswith("$2b$") and CLAVE not in clave_guardada
    detalle = consultar_valor(app, "SELECT detalle FROM bitacora WHERE accion = 'cliente_registrado' "
                                   "ORDER BY id DESC LIMIT 1")
    assert "ana" not in detalle.lower() and "quispe" not in detalle.lower()   # sin datos personales


def test_cc02_los_datos_se_revisan_y_un_correo_tiene_una_sola_cuenta(cliente, sin_cuentas):
    assert crear(cliente).status_code == 303
    salir(cliente)
    repetido = crear(cliente, correo="ANA.Quispe@Example.com")               # en mayúsculas: el mismo
    assert repetido.status_code == 422 and "Ya hay una cuenta con ese correo" in repetido.get_data(True)
    debil = crear(cliente, correo="otra@example.com", clave="totora", repetir="totora")
    assert debil.status_code == 422 and "Al menos 10 caracteres" in debil.get_data(True)
    distintas = crear(cliente, correo="otra@example.com", repetir="Totora-2026y")
    assert distintas.status_code == 422 and "no son iguales" in distintas.get_data(True)
    sin_acepta = crear(cliente, correo="otra@example.com", acepta="")
    assert sin_acepta.status_code == 422 and "política de privacidad" in sin_acepta.get_data(True)
    robot = crear(cliente, correo="robot@example.com", sitio_web="http://spam.example")
    assert robot.status_code == 303 and robot.headers["Location"].endswith("/")


def test_cc03_entrar_con_mensaje_generico_y_freno_de_intentos(cliente, sin_cuentas):
    crear(cliente)
    salir(cliente)
    mala = entrar(cliente, clave="Equivocada-99")
    otro = entrar(cliente, correo="nadie@example.com")
    for respuesta in (mala, otro):                 # nunca dice si falló el correo o la contraseña
        assert respuesta.status_code == 401 and "Correo o contraseña incorrectos." in respuesta.get_data(True)
    assert entrar(cliente).status_code == 303
    salir(cliente)
    for _ in range(6):
        entrar(cliente, clave="Equivocada-99")
    assert entrar(cliente, clave="Equivocada-99").status_code == 429       # 8 por cada 15 minutos


def test_cc04_la_sesion_del_cliente_no_llega_al_panel_y_cambiar_la_clave_cierra_las_otras(app, cliente, sin_cuentas):
    crear(cliente)
    panel = cliente.get("/panel")
    assert panel.status_code == 302 and "/entrar" in panel.headers["Location"]   # no es del personal
    otro = app.test_client()
    assert entrar(otro).status_code == 303 and otro.get("/cuenta").status_code == 200
    pagina = cliente.get("/cuenta/contrasena")
    cambio = cliente.post("/cuenta/contrasena", data={
        "csrf_token": token_csrf(pagina), "actual": CLAVE, "nueva": "Balsa-de-totora7",
        "repetir": "Balsa-de-totora7"})
    assert cambio.status_code == 303 and cliente.get("/cuenta").status_code == 200   # esta sigue
    assert otro.get("/cuenta").status_code == 302                                    # la otra no
    # El personal con su sesión tampoco ve la cuenta del cliente
    personal = app.test_client()
    iniciar_sesion(personal, "operador")
    assert personal.get("/cuenta").status_code == 302


def test_cc05_reservar_con_la_cuenta_llena_los_datos_y_la_reserva_queda_en_mis_reservas(app, cliente, salida_prueba, sin_cuentas):
    crear(cliente)
    salida_id = salida_prueba(dias=21)
    formulario, codigo = reservar(cliente, salida_id)
    assert 'value="Ana"' in formulario and f'value="{CORREO}"' in formulario and 'value="951234567"' in formulario
    assert consultar_valor(app, "SELECT cliente_id FROM reserva WHERE codigo = %s", (codigo,)) is not None
    mis = cliente.get("/cuenta").get_data(True)
    assert codigo in mis and "1 pasajero" in mis
    # Otra sesión: sin la cuenta pide el documento; con la cuenta la abre directo
    otro = app.test_client()
    assert "Ver el boleto" not in otro.get(f"/reservas/{codigo}").get_data(True)
    entrar(otro)
    abierta = otro.get(f"/reservas/{codigo}").get_data(True)
    assert "Quispe Mamani" in abierta
    # La reserva de otra persona no se abre con esta cuenta
    ajena = consultar_valor(app, "SELECT codigo FROM reserva WHERE cliente_id IS NULL LIMIT 1")
    assert "Quispe Mamani" not in otro.get(f"/reservas/{ajena}").get_data(True)


def test_cc06_con_el_correo_confirmado_se_ven_las_reservas_hechas_antes_con_ese_correo(app, cliente, salida_prueba, sin_cuentas):
    salida_id = salida_prueba(dias=22)
    _, antes = reservar(app.test_client(), salida_id, correo=CORREO)   # sin cuenta, con ese correo
    crear(cliente)
    html = cliente.get("/cuenta").get_data(True)
    assert antes not in html                                           # aún sin confirmar
    enlace = re.search(r'href="http://localhost(/cuenta/confirmar/[^"]+)"', html).group(1)
    assert cliente.get(enlace[:-3] + "xyz").status_code == 404         # enlace alterado
    confirmado = cliente.get(enlace)
    assert confirmado.status_code == 302
    assert antes in cliente.get("/cuenta").get_data(True)
    assert consultar_valor(app, "SELECT correo_confirmado_en IS NOT NULL FROM cliente WHERE correo = %s",
                           (CORREO,)) == 1


def test_cc07_olvide_la_clave_mismo_mensaje_y_el_enlace_sirve_una_vez(app, cliente, sin_cuentas):
    crear(cliente)
    salir(cliente)
    pagina = cliente.get("/cuenta/olvide")
    nadie = cliente.post("/cuenta/olvide", data={"csrf_token": token_csrf(pagina), "correo": "nadie@example.com"})
    assert nadie.status_code == 303 and nadie.headers["Location"].endswith("/cuenta/entrar")
    aviso = cliente.get("/cuenta/entrar").get_data(True)
    assert "Si hay una cuenta con ese correo" in aviso                 # el mismo mensaje, sin pista
    assert "/cuenta/restablecer/" not in aviso                         # y sin enlace: no hay cuenta
    pagina = cliente.get("/cuenta/olvide")
    cliente.post("/cuenta/olvide", data={"csrf_token": token_csrf(pagina), "correo": CORREO})
    html = cliente.get("/cuenta/entrar").get_data(True)
    assert "Si hay una cuenta con ese correo" in html
    enlace = re.search(r'href="http://localhost(/cuenta/restablecer/[^"]+)"', html).group(1)
    formulario = cliente.get(enlace)
    hecho = cliente.post(enlace, data={"csrf_token": token_csrf(formulario), "nueva": "Nueva-clave-55",
                                       "repetir": "Nueva-clave-55"})
    assert hecho.status_code == 303 and cliente.get("/cuenta").status_code == 200
    otra_vez = cliente.get(enlace)                                     # ya se usó: no sirve
    assert otra_vez.status_code == 302 and otra_vez.headers["Location"].endswith("/cuenta/olvide")
    salir(cliente)
    assert entrar(cliente, clave="Nueva-clave-55").status_code == 303


def test_cc08_borrar_la_cuenta_pide_la_clave_y_las_reservas_quedan(app, cliente, salida_prueba, sin_cuentas):
    crear(cliente)
    _, codigo = reservar(cliente, salida_prueba(dias=23))
    pagina = cliente.get("/cuenta/borrar")
    mala = cliente.post("/cuenta/borrar", data={"csrf_token": token_csrf(pagina), "clave": "Equivocada-99",
                                                "entiendo": "y"})
    assert mala.status_code == 422 and "La contraseña no es correcta." in mala.get_data(True)
    pagina = cliente.get("/cuenta/borrar")
    hecho = cliente.post("/cuenta/borrar", data={"csrf_token": token_csrf(pagina), "clave": CLAVE, "entiendo": "y"})
    assert hecho.status_code == 303
    assert consultar_valor(app, "SELECT COUNT(*) FROM cliente WHERE correo = %s", (CORREO,)) == 0
    assert consultar_valor(app, "SELECT cliente_id IS NULL FROM reserva WHERE codigo = %s", (codigo,)) == 1
    assert cliente.get("/cuenta").status_code == 302


def test_cc09_en_ingles(cliente, sin_cuentas):
    cliente.get("/idioma/en")
    pagina = cliente.get("/cuenta/crear").get_data(True)
    assert "Create your account" in pagina and "I have read and accept the privacy policy" in pagina
    debil = crear(cliente, clave="totora", repetir="totora").get_data(True)
    assert "At least 10 characters (it has 6)." in debil
    crear(cliente)
    assert "My bookings" in cliente.get("/cuenta").get_data(True)


def test_cc10_el_encabezado_lleva_a_la_cuenta_y_el_celular_no_guarda_sus_paginas(cliente, sin_cuentas):
    inicio = cliente.get("/").get_data(True)
    assert 'href="/cuenta/entrar"' in inicio                           # «Entrar» del turista
    assert 'href="/entrar"' in cliente.get("/cuenta/entrar").get_data(True)   # el del personal
    sw = cliente.get("/sw.js").get_data(True)
    assert '"/cuenta"' in sw.split("SOLO_RED", 1)[1].split("]", 1)[0]


# --- En el panel: el administrador (v2.15) ------------------------------------------------------

def test_cc11_el_admin_ve_las_cuentas_sin_la_contrasena_y_nadie_mas_del_personal(app, sin_cuentas):
    from app.modelos import PermisoDenegado
    from app.modelos import cliente as modelo_cliente

    crear(app.test_client())                                         # la cuenta más nueva: Ana
    admin = app.test_client()
    iniciar_sesion(admin, "admin")
    html = admin.get("/panel/clientes").get_data(True)
    total = consultar_valor(app, "SELECT COUNT(*) FROM cliente")
    assert f"{total} cuenta(s)" in html and total >= 6               # las 5 de la semilla y Ana
    assert html.index(CORREO) < html.index("camille.durand@correo.example")   # la más nueva arriba
    assert "Sin confirmar" in html and "Confirmado" in html and "Francia · inglés" in html
    assert "$2b$" not in html                                        # ni el hash de la contraseña
    assert 'href="/panel/clientes"' in admin.get("/panel").get_data(True)     # en el resumen y el menú
    for usuario in ("operador", "guia.elena", "capitan.teodoro"):
        personal = app.test_client()
        iniciar_sesion(personal, usuario)
        assert personal.get("/panel/clientes").status_code == 403
    with app.app_context(), pytest.raises(PermisoDenegado):          # y otra vez en el modelo
        modelo_cliente.listar_para_admin(actor(2))


def test_cc12_desactivar_una_cuenta_cierra_su_sesion_y_no_la_deja_entrar(app, sin_cuentas):
    turista = app.test_client()
    crear(turista)
    cliente_id = consultar_valor(app, "SELECT id FROM cliente WHERE correo = %s", (CORREO,))
    url = f"/panel/clientes/{cliente_id}/desactivar"
    admin = app.test_client()
    iniciar_sesion(admin, "admin")
    assert admin.post(url).status_code == 400                        # sin token CSRF
    operador = app.test_client()
    iniciar_sesion(operador, "operador")
    token = token_csrf(operador.get("/panel/mi-cuenta"))
    assert operador.post(url, data={"csrf_token": token}).status_code == 403

    hecho = admin.post(url, data={"csrf_token": token_csrf(admin.get("/panel/clientes"))})
    assert hecho.status_code == 303 and hecho.headers["Location"].endswith("/panel/clientes")
    assert "quedó desactivada" in admin.get("/panel/clientes").get_data(True)
    assert turista.get("/cuenta").status_code == 302                 # pierde la sesión al instante
    rechazo = entrar(turista)                                        # y no entra: el mensaje de siempre
    assert rechazo.status_code == 401 and "Correo o contraseña incorrectos." in rechazo.get_data(True)

    admin.post(f"/panel/clientes/{cliente_id}/activar",
               data={"csrf_token": token_csrf(admin.get("/panel/clientes"))})
    assert entrar(turista).status_code == 303
    acciones = consultar_valor(
        app, "SELECT GROUP_CONCAT(accion ORDER BY id) FROM bitacora WHERE tabla_afectada = 'cliente' "
             "AND registro_id = %s AND usuario_id = 1", (cliente_id,))
    assert acciones == "cliente_desactivado,cliente_activado"        # a nombre del admin
    bitacora = admin.get("/panel/bitacora").get_data(True)
    assert "Desactivó una cuenta de cliente" in bitacora and "Cliente: creó su cuenta" in bitacora
