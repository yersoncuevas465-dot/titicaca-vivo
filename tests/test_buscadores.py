"""v2.14: lo que piden los buscadores y la vista previa al compartir un enlace.

- /robots.txt deja recorrer lo público y no lo de una persona (panel, cuenta, reservas).
- /sitemap.xml lista las páginas públicas con cada comunidad.
- Cada página trae Open Graph: al compartirla por WhatsApp sale su título, una descripción y una
  imagen de 1200×630 (que no cuenta en los 100 KB: solo se nombra en un <meta>).
"""

import re
from pathlib import Path

from PIL import Image

IMAGEN = Path(__file__).resolve().parent.parent / "app" / "estaticos" / "img" / "compartir.jpg"


def test_bu01_robots_no_deja_recorrer_lo_de_una_persona(cliente):
    respuesta = cliente.get("/robots.txt")
    texto = respuesta.get_data(True)
    assert respuesta.status_code == 200 and respuesta.mimetype == "text/plain"
    for privada in ("/panel", "/cuenta", "/reservas/", "/mi-reserva", "/entrar"):
        assert f"Disallow: {privada}\n" in texto, privada
    assert "Disallow: /salidas\n" not in texto and "Sitemap: http://localhost/sitemap.xml" in texto


def test_bu02_el_mapa_del_sitio_lista_las_paginas_publicas_y_cada_comunidad(cliente):
    respuesta = cliente.get("/sitemap.xml")
    direcciones = re.findall(r"<loc>([^<]+)</loc>", respuesta.get_data(True))
    assert respuesta.mimetype == "application/xml"
    for pagina in ("/", "/salidas", "/comunidades", "/recorrido", "/experiencias"):
        assert f"http://localhost{pagina}" in direcciones, pagina
    assert "http://localhost/comunidades/taquile" in direcciones
    assert not any("/panel" in d or "/cuenta" in d or "/reservar" in d for d in direcciones)
    for direccion in direcciones:                              # cada una responde
        assert cliente.get(direccion.removeprefix("http://localhost")).status_code == 200, direccion


def test_bu03_al_compartir_sale_el_titulo_la_descripcion_y_la_imagen(cliente):
    html = cliente.get("/recorrido").get_data(True)
    assert '<meta property="og:title" content="Navega el lago">' in html
    assert '<meta property="og:image" content="http://localhost/estaticos/img/compartir.jpg">' in html
    cliente.get("/idioma/en")
    assert 'content="Boat trips and community-based tourism on Lake Titicaca, Puno."' in cliente.get("/").get_data(True)
    with Image.open(IMAGEN) as imagen:
        assert imagen.size == (1200, 630)
    assert IMAGEN.stat().st_size < 100 * 1024
