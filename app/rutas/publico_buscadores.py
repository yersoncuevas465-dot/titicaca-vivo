"""v2.14: lo que piden los buscadores (Google, Bing) para encontrar las páginas del turista.

- /robots.txt: qué pueden recorrer. El panel, la cuenta, las reservas y los formularios no
  (son de una persona o no sirven en un buscador).
- /sitemap.xml: la lista de las páginas públicas, con cada comunidad.

La vista previa al compartir un enlace (WhatsApp, Facebook) está en base.html (Open Graph).
Las rutas se registran en el blueprint `publico`. Ningún SQL aquí.
"""

from xml.sax.saxutils import escape

from flask import Response, url_for

from app.modelos import comunidad
from app.rutas.publico import bp

PAGINAS = ("publico.inicio", "publico.salidas", "publico.comunidades", "publico.recorrido",
           "publico.experiencias", "publico.productos", "publico.galeria", "publico.alertas",
           "publico.grupos", "publico.contacto", "publico.privacidad", "publico.condiciones")
PRIVADAS = ("/panel", "/catalogos", "/entrar", "/recuperar", "/cuenta", "/reservas/",
            "/mi-reserva", "/salidas/*/reservar", "/api/", "/idioma/")


@bp.route("/robots.txt")
def robots():
    lineas = ["User-agent: *", *(f"Disallow: {ruta}" for ruta in PRIVADAS), "",
              f"Sitemap: {url_for('publico.mapa_del_sitio', _external=True)}", ""]
    return Response("\n".join(lineas), mimetype="text/plain")


@bp.route("/sitemap.xml")
def mapa_del_sitio():
    direcciones = [url_for(pagina, _external=True) for pagina in PAGINAS]
    direcciones += [url_for("publico.detalle_comunidad", slug=c["slug"], _external=True)
                    for c in comunidad.listar_publicas()]
    xml = "".join(f"<url><loc>{escape(d)}</loc></url>" for d in direcciones)
    return Response('<?xml version="1.0" encoding="UTF-8"?>\n'
                    f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml}</urlset>\n',
                    mimetype="application/xml")
