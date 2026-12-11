"""Titicaca Vivo: fábrica de la aplicación (app factory).

Capas: rutas (blueprints) → modelos (reglas + SQL) → plantillas.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Flask, g, request, session, url_for

from app.config import Config


def crear_app(config_clase=Config):
    app = Flask(__name__, template_folder="plantillas", static_folder="estaticos")
    app.config.from_object(config_clase)
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Falta SECRET_KEY en el archivo .env (ver .env.example).")
    saltos = app.config.get("PROXY_SALTOS", 0)
    if saltos:
        # Práctica 14: detrás del proxy de Render, la IP y el https del turista vienen en
        # X-Forwarded-For y X-Forwarded-Proto. Sin esto, el freno vería una sola IP para todos.
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=saltos, x_proto=saltos)

    from app import bd, comandos, errores, registro, seguridad
    from app.rutas import (
        apis,
        autenticacion,
        catalogos,
        cobro,  # noqa: F401 (registra sus rutas en el panel y en publico)
        cuenta_cliente,
        panel,
        panel_clientes,  # noqa: F401 (registra sus rutas en el panel)
        panel_libro,  # noqa: F401 (registra sus rutas en el panel)
        panel_productos,  # noqa: F401 (registra sus rutas en el panel)
        panel_reservas,  # noqa: F401 (registra sus rutas en el panel)
        panel_seguimiento,  # noqa: F401 (registra sus rutas en el panel)
        publico,
        publico_buscadores,  # noqa: F401 (registra sus rutas en publico)
        publico_experiencias,  # noqa: F401 (registra sus rutas en publico)
        publico_libro,  # noqa: F401 (registra sus rutas en publico)
        publico_movil,  # noqa: F401 (registra sus rutas en publico)
        publico_productos,  # noqa: F401 (registra sus rutas en publico)
        publico_recorrido,  # noqa: F401 (registra sus rutas en publico)
        reservas,
    )
    from app.servicios import (
        dominio,
        estaticos,
        formato,
        fotos,
        fuentes,
        imagenes,
        paypal,
        qr_cobro,
        textos,
        whatsapp,
    )

    # v2.17 (D-129): con dominio propio, las otras direcciones mandan a él. Va primero: así una
    # visita por la dirección vieja no llega a tocar la base ni el freno de intentos.
    dominio.configurar(app)
    registro.configurar(app)
    bd.init_app(app)
    seguridad.init_app(app)
    comandos.registrar(app)
    errores.registrar(app)
    formato.registrar(app)
    estaticos.registrar(app)

    app.register_blueprint(publico.bp)
    app.register_blueprint(autenticacion.bp)
    app.register_blueprint(panel.bp)
    app.register_blueprint(reservas.bp)
    app.register_blueprint(cuenta_cliente.bp)            # v2.14: las cuentas de cliente
    app.register_blueprint(catalogos.bp)
    app.register_blueprint(apis.bp)

    def estatico(archivo):
        # ?v=versión: al publicar una versión nueva el navegador baja el archivo otra vez
        return url_for("static", filename=archivo, v=app.config["VERSION"])

    def foto_producto(foto):
        """v2.9 (D-121): la URL de la foto de un producto, de la semilla o subida."""
        if foto.startswith(fotos.PREFIJO):
            return url_for("publico.foto_subida", nombre=foto.removeprefix(fotos.PREFIJO))
        return estatico(foto)

    def anio_actual():
        return datetime.now(ZoneInfo(app.config["ZONA_HORARIA"])).year

    def whatsapp_agencia():
        """El enlace wa.me de la agencia para el pie de página (v2.7), o None sin número."""
        numero = app.config["AGENCIA_WHATSAPP"]
        if not numero:
            return None
        saludo = textos.t("Hola, quiero información sobre las salidas al lago.")
        return whatsapp.enlace(saludo, numero)

    # Globales de Jinja (y no context_processor): así también las ven los macros importados.
    app.jinja_env.globals.update(estatico=estatico, foto_comunidad=imagenes.foto_comunidad,
                                 foto_producto=foto_producto,
                                 fondo_de_pagina=imagenes.fondo_de_pagina,
                                 estado_visible=formato.estado_visible,
                                 t=textos.t, fuerte=textos.fuerte, contador=textos.contador,
                                 idioma_actual=textos.idioma, idiomas=textos.IDIOMAS,
                                 anio_actual=anio_actual, whatsapp_agencia=whatsapp_agencia,
                                 hay_qr=qr_cobro.hay, cliente_actual=seguridad.cliente_actual,
                                 aviso_oficial=fuentes.aviso_oficial,           # v2.21
                                 fuentes_oficiales=fuentes.PAGINAS,
                                 pago_en_linea=paypal.disponible,
                                 idioma_en_espanol=lambda c: textos.EN_ESPANOL.get(c, c))

    @app.before_request
    def fijar_idioma():
        # El turista elige español o inglés (queda en su sesión); el panel queda en español (8.9).
        # «apis» responde al formulario de reserva: sus mensajes van en el idioma del turista.
        en_paginas_del_turista = request.blueprint in ("publico", "reservas", "apis", "cuenta",
                                                       None)
        g.idioma = session.get("idioma", "es") if en_paginas_del_turista else "es"

    return app
