"""Frente nuevo de las páginas públicas (v2.11 y v2.12).

v2.11: portada a lo ancho y movimiento al bajar, solo con CSS.
v2.12 (estilo de estudio): la portada es una escena del lago en capas (SVG: Cordillera Real,
Inti, olas y una balsa de totora) que reacciona al mouse y cambia de luz al bajar; cursor propio,
botones magnéticos, titulares que suben, menú a pantalla completa en el celular, comunidades en
lista grande con su foto flotante y una pista horizontal con las paradas.
v2.21 (observaciones de los compañeros): el cambio de página es un fundido suave en todas las
páginas (antes, un telón), el cursor es un aro que no tapa nada, la portada muestra el título
entero y el buscador apenas se abre, y el menú deja a la vista lo principal y el resto en «Más».
Todo en js/animaciones.js y css/animaciones.css, solo en las páginas públicas, quieto con
«reducir movimiento» y sin cursor ni imán en pantallas táctiles. La escena reemplaza a la foto:
así la portada sigue bajo los 100 KB.
"""

import re
from pathlib import Path

from app.servicios import estaticos

ESTATICOS = Path(__file__).resolve().parent.parent / "app" / "estaticos"


def test_fr01_la_portada_es_una_escena_del_lago_en_capas(cliente):
    html = cliente.get("/").get_data(True)
    assert '<svg class="escena"' in html
    for capa in ("escena__inti", "escena__cordillera", "escena__olas", "escena__balsa"):
        assert capa in html, capa
    assert "/img/fondos/" not in html              # ni foto grande ni marca de agua: la escena es SVG
    assert 'class="boton boton--claro" href="/salidas"' in html and 'href="#titulo-rutas"' in html


def test_fr02_el_movimiento_respeta_reducir_movimiento_y_navegadores_sin_soporte(cliente):
    css = cliente.get("/estaticos/css/animaciones.css").get_data(True)   # compacto desde la v2.19
    antes, movimiento = css.split("@media (prefers-reduced-motion:no-preference)", 1)
    assert "animation" not in antes and "transition" not in antes   # fuera de ese bloque, quieto
    assert "@supports (animation-timeline:view())" in movimiento     # al bajar: solo donde existe
    # v2.21: el cambio de página suave vale para todas (estilos.css) y respeta «reducir movimiento»
    todo = cliente.get("/estaticos/css/estilos.css").get_data(True)
    antes, suave = todo.split("@view-transition{navigation:auto}", 1)
    assert antes.rstrip().endswith("@media (prefers-reduced-motion:no-preference){")
    assert "view-transition-name:cabecera" in suave and "cortina" not in todo


def test_fr03_solo_las_paginas_publicas_cargan_el_movimiento(cliente, salida_prueba):
    for url in ("/", "/comunidades", "/salidas"):
        html = cliente.get(url).get_data(True)
        assert "/estaticos/css/animaciones.css" in html, url
        assert '<script src="/estaticos/js/animaciones.js?v=' in html, url
        assert '<script src="/estaticos/js/intro.js?v=' in html, url
    # El formulario de reserva es la página más pesada (hasta 10 pasajeros): sin movimiento.
    formulario = cliente.get(f"/salidas/{salida_prueba()}/reservar").get_data(True)
    assert "animaciones" not in formulario and "intro.js" not in formulario


def test_fr04_sin_red_el_movimiento_tambien_esta(cliente):
    sw = cliente.get("/sw.js").get_data(True)
    for archivo in ("css/animaciones.css", "js/animaciones.js", "js/intro.js"):
        assert archivo in sw, archivo


def test_fr05_el_menu_del_celular_es_accesible_y_sin_javascript_queda_como_antes(cliente):
    html = cliente.get("/").get_data(True)
    assert ('<button class="menu-boton" type="button" aria-expanded="false" aria-controls="menu-publico" '
            'data-cerrar="Cerrar" hidden>Menú</button>') in html      # hidden: sin JS no aparece
    assert 'id="menu-publico"' in html


def test_fr06_la_portada_muestra_el_titulo_entero_y_el_buscador_y_el_cursor_no_tapa(cliente):
    """Observaciones de los compañeros (2/12): el título se veía cortado, no se sabía por dónde
    empezar y el cursor tapaba las tarjetas con la palabra «Zarpar»."""
    html = cliente.get("/").get_data(True)
    portada = html.split('class="portada ', 1)[1].split("</section>", 1)[0]
    assert '<h1 id="titulo-portada">Vive el lago con las comunidades que lo habitan</h1>' in portada
    assert 'class="tarjeta buscador"' in portada and 'id="buscar-fecha"' in portada
    assert html.count('class="comunidad-fila"') == 6 and html.count('data-cursor="') == 0
    js = cliente.get("/estaticos/js/animaciones.js").get_data(True)
    css = cliente.get("/estaticos/css/animaciones.css").get_data(True)
    assert "cursor__texto" not in js + css and "pildora" not in css
    assert '".bloque > h2, .pista h2"' in js               # el título de la portada no se parte


def test_fr08_el_menu_deja_lo_principal_a_la_vista_y_lo_demas_en_mas(cliente):
    html = cliente.get("/").get_data(True)
    fila = html.split('class="contenedor subnav__fila">', 1)[1].split("</nav>", 1)[0]
    a_la_vista, en_mas = fila.split('<details class="subnav__mas">', 1)
    assert [t in a_la_vista for t in (">Salidas<", ">Comunidades<", ">Productos<", ">Alertas<",
                                      ">Mi reserva<")] == [True] * 5
    assert a_la_vista.count("<a ") == 5 and en_mas.count("<a ") == 5
    assert "Más: Experiencias" in cliente.get("/experiencias").get_data(True)


def test_fr07_el_javascript_respeta_reducir_movimiento_y_las_pantallas_tactiles(cliente):
    js = cliente.get("/estaticos/js/animaciones.js").get_data(True)
    assert "prefers-reduced-motion: reduce" in js and "pointer: fine" in js
    intro = cliente.get("/estaticos/js/intro.js").get_data(True)
    assert "sessionStorage" in intro and "try" in intro and "prefers-reduced-motion: reduce" in intro


def test_fr08_el_detalle_de_salida_muestra_las_paradas_en_una_pista_horizontal(cliente):
    html = cliente.get("/salidas/10").get_data(True)
    pista = html.split('<section class="pista', 1)[1]
    assert 'class="paradas pista__lista"' in pista
    assert pista.index(">Uros<") < pista.index(">Taquile<")         # en el orden de la visita
    # Su estilo solo lo baja esta página; la pista oscura ocupa el lugar de la marca de agua
    assert "/estaticos/css/pista.css" in html and "/img/fondos/" not in html
    assert "/estaticos/css/pista.css" not in cliente.get("/").get_data(True)


def test_fr09_las_cifras_cuentan_y_sin_javascript_queda_el_numero(cliente):
    html = cliente.get("/").get_data(True)
    assert re.search(r'<span class="cifra" data-contador="3812">3 812</span> m', html)
    cliente.get("/idioma/en")
    assert '<span class="cifra" data-contador="3812">3,812</span> m' in cliente.get("/").get_data(True)


def test_fr11_una_sola_familia_anfitriona_va_en_singular(cliente):
    """La lista grande de la portada decía «1 familias anfitrionas» (y experiencias también)."""
    for idioma, singular, mal in (("es", "1 familia anfitriona", "1 familias"), ("en", "1 host family", "1 host families")):
        cliente.get(f"/idioma/{idioma}")
        for url in ("/", "/experiencias"):
            html = cliente.get(url).get_data(True)
            assert singular in html and mal not in html and f">1</span> {mal.split()[1]}" not in html, (idioma, url)


def test_fr10_el_css_y_el_js_bajan_sin_comentarios_y_los_archivos_los_conservan(cliente):
    """Como un minificador: el navegador no necesita los comentarios, el equipo sí."""
    for archivo in ("css/estilos.css", "css/animaciones.css", "js/animaciones.js", "js/intro.js"):
        fuente = (ESTATICOS / archivo).read_bytes()
        servido = cliente.get(f"/estaticos/{archivo}").get_data()
        assert b"/*" in fuente and b"/*" not in servido and len(servido) < len(fuente), archivo
    js = cliente.get("/estaticos/js/animaciones.js").get_data(True)
    assert "\n//" not in js and "\n " not in js                     # ni líneas de comentario ni sangría
    # Un // al final de una línea de código se deja: puede ser parte de un texto
    codigo = b'  const u = "https://x"; // fin\n  // nota\n  /* bloque\n  */\n  u();\n'
    assert estaticos.sin_comentarios(codigo, "js") == b'const u = "https://x"; // fin\nu();\n'
