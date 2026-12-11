"""Productos y artesanías de las islas (v2.9): lo que ofrecen la agencia y los residentes de
cada comunidad, con su precio, sus características y dónde encontrarlo.

Se filtra por lugar y por categoría (listas blancas). Las rutas se registran en el blueprint
`publico` (url /productos). Ningún SQL aquí.
"""

from flask import (
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from app.modelos import producto as modelo_producto
from app.rutas.publico import bp
from app.servicios import formato, fotos, whatsapp
from app.servicios.textos import t, texto_plano

EN_PUNO = "puno"         # el filtro de los productos que tiene la agencia en Puno


def lugar_de(p):
    return p["comunidad_slug"] or EN_PUNO


@bp.route("/productos")
def productos():
    todos = modelo_producto.publicados()
    # Los lugares con productos: primero Puno (la agencia) y luego las comunidades, por nombre
    lugares = {}
    for p in sorted(todos, key=lambda p: (p["comunidad_slug"] is not None, p["comunidad"] or "")):
        nombre, cuantos = lugares.get(lugar_de(p), (p["comunidad"] or "Puno", 0))
        lugares[lugar_de(p)] = (nombre, cuantos + 1)
    lugar = request.args.get("lugar")
    if lugar not in lugares:                        # lista blanca
        lugar = None
    categoria = request.args.get("categoria")
    if categoria not in modelo_producto.CATEGORIAS:
        categoria = None
    del_lugar = [p for p in todos if lugar is None or lugar_de(p) == lugar]
    return render_template(
        "publico/productos.html", lugar=lugar, categoria=categoria, lugares=lugares,
        total=len(todos), en_el_lugar=len(del_lugar), categorias=modelo_producto.CATEGORIAS,
        por_categoria={c: sum(p["categoria"] == c for p in del_lugar)
                       for c in modelo_producto.CATEGORIAS},
        productos=[p for p in del_lugar if categoria is None or p["categoria"] == categoria])


@bp.route("/productos/<int:producto_id>/consultar")
def consultar_producto(producto_id):
    """v2.21 (observación de un compañero): «Consultar» abre WhatsApp con quien lo vende (el
    número que puso en su producto) o, si no puso uno, con la agencia, con el mensaje ya escrito
    en el idioma de la página. Sin ningún número, lleva a Contacto. El enlace de la página es
    corto (este) y el servidor arma el de WhatsApp: así /productos sigue liviana."""
    p = modelo_producto.publicado(producto_id)
    if p is None:
        abort(404)
    numero = p["whatsapp"] or current_app.config["AGENCIA_WHATSAPP"]
    if not numero:
        return redirect(url_for("publico.contacto"))
    texto = texto_plano("Hola, vi «{producto}» ({precio}) en la página de Titicaca Vivo. "
                        "¿Todavía lo tienen?", producto=t(p["nombre"]),
                        precio=formato.soles(p["precio"]))
    return redirect(whatsapp.enlace(texto, numero))


@bp.route("/fotos/productos/<nombre>")
def foto_subida(nombre):
    """La foto que subió un residente o el operador (D-121): no está en los estáticos ni en git.

    Solo nombres que da servicios/fotos.py (20 letras al azar y .webp): nada de rutas ajenas."""
    if not fotos.es_nombre_valido(nombre):
        abort(404)
    return send_from_directory(fotos.carpeta(), nombre, mimetype="image/webp", max_age=86400)
