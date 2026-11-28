"""«Navega el lago» (v2.13): el recorrido 3D por las comunidades, con WebGL propio.

La página es HTML de verdad: un capítulo por comunidad, en el orden de una vuelta por el lago
desde Puno, con sus datos de la base, su foto y el enlace a sus salidas. js/recorrido.js le pone
detrás la escena del lago, armada con la misma geografía del mapa (data-lago). Sin WebGL o con
«reducir movimiento» quedan los capítulos con sus fotos. Sin librerías ni CDN: la página sigue
bajo los 100 KB (tests/test_rendimiento.py la mide en español y en inglés).
"""

import json
import re

from app.servicios import mapa
from tests.conftest import ejecutar_y_confirmar

ORDEN = ["uros", "luquina-chico", "taquile", "amantani", "ticonata", "llachon"]


def capitulos(html):
    return re.findall(r'<section class="capitulo[^"]*" id="capitulo-([a-z-]+)"', html)


def capitulo(html, slug):
    return html.split(f'id="capitulo-{slug}"', 1)[1].split("</section>", 1)[0]


def test_rc01_un_capitulo_por_comunidad_en_el_orden_del_viaje(cliente):
    html = cliente.get("/recorrido").get_data(True)
    assert capitulos(html) == ["llegada", *ORDEN, "cierre"]
    for slug in ORDEN:
        bloque = capitulo(html, slug)
        assert f'href="/comunidades/{slug}#titulo-proximas"' in bloque, slug      # sus salidas
        assert f'src="/estaticos/img/comunidades/{slug}.webp' in bloque and 'loading="lazy"' in bloque
    amantani = capitulo(html, "amantani")
    assert "Visita de" in amantani and "Noche con una familia anfitriona" in amantani
    assert 'data-contador="4">4</span> familias anfitrionas' in amantani          # datos de la base
    assert "1 familia anfitriona" in capitulo(html, "taquile")
    assert html.count("<h1") == 1 and 'href="/salidas"' in capitulo(html, "cierre")


def test_rc02_la_escena_es_decorativa_y_usa_la_geografia_del_mapa(cliente):
    html = cliente.get("/recorrido").get_data(True)
    assert '<canvas class="travesia__lienzo" aria-hidden="true"></canvas>' in html
    lago = json.loads(re.search(r"data-lago='([^']+)'", html).group(1))
    px, py = mapa.proyectar(*mapa.PUNO)
    ux, uy = mapa.proyectar(-15.817, -69.968)                   # Uros, como en la semilla
    assert lago["lugares"]["uros"] == [round(ux - px, 1), round(uy - py, 1)]
    assert len(lago["tierra"]) == len(mapa.TIERRA) and set(lago["islas"]) == {"amantani", "taquile", "ticonata"}


def test_rc03_en_ingles(cliente):
    cliente.get("/idioma/en")
    html = cliente.get("/recorrido").get_data(True)
    assert "Sail the lake" in html and "See trips to Uros" in html
    assert "Islands that float" in html and "Day visit" in html and "Visita de" not in html


def test_rc04_sin_librerias_quieto_con_reducir_movimiento_y_liviano_en_el_celular(cliente):
    html = cliente.get("/recorrido").get_data(True)
    assert '<script src="/estaticos/js/recorrido.js?v=' in html and "/estaticos/css/recorrido.css" in html
    assert "vendor" not in html and "cdn" not in html.lower()
    js = cliente.get("/estaticos/js/recorrido.js").get_data(True)
    for clave in ('getContext("webgl"', "prefers-reduced-motion: reduce", "pointer: coarse",
                  "visibilitychange", "devicePixelRatio"):
        assert clave in js, clave
    # Solo esta página baja el 3D
    assert "recorrido.js" not in cliente.get("/").get_data(True)


def test_rc05_se_llega_desde_el_menu_y_la_portada(cliente):
    for url in ("/", "/salidas", "/comunidades"):
        assert 'href="/recorrido"' in cliente.get(url).get_data(True), url
    assert 'href="/recorrido" aria-current="page"' in cliente.get("/recorrido").get_data(True)


def test_rc06_una_comunidad_inactiva_sale_del_recorrido(app, cliente):
    ejecutar_y_confirmar(app, "UPDATE comunidad SET activa = 0 WHERE slug = 'ticonata'")
    try:
        html = cliente.get("/recorrido").get_data(True)
        assert "ticonata" not in capitulos(html) and "llachon" in capitulos(html)
        assert '"ticonata"' not in html.split("data-lago='", 1)[1].split("'", 1)[0].split('"lugares"', 1)[1]
    finally:
        ejecutar_y_confirmar(app, "UPDATE comunidad SET activa = 1 WHERE slug = 'ticonata'")


def test_rc07_sin_red_tambien_se_navega(cliente):
    sw = cliente.get("/sw.js").get_data(True)
    assert "js/recorrido.js" in sw and "css/recorrido.css" in sw and '"/recorrido"' in sw
