"""v2.19 (D-132): modo normal y modo oscuro, a elección de quien visita.

El normal va por defecto, aunque el equipo tenga el sistema en oscuro. El botón de la cabecera lo
cambia y el navegador lo recuerda. El modo oscuro solo cambia las variables de color de
estilos.css, y cada texto mantiene el contraste AA en los dos modos: aquí se calcula con la
fórmula de la WCAG 2.1. Las ilustraciones y los documentos (la portada, el mapa, el boleto...) se
ven igual en los dos modos, y al imprimir siempre sale el normal.
"""

import re
from pathlib import Path

import pytest

from app.servicios import estaticos
from tests.conftest import iniciar_sesion

CSS = (Path(__file__).resolve().parent.parent / "app" / "estaticos" / "css" / "estilos.css").read_text(
    encoding="utf-8")


def _paleta(inicio):
    """Las variables de color (--nombre: #hex) del bloque que empieza con el patrón `inicio`.
    Un #fff se pasa a #ffffff."""
    bloque = CSS[re.search(inicio, CSS).start():]
    bloque = bloque[:bloque.index("}")]
    colores = re.findall(r"--([\w-]+):\s*#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\s*;", bloque)
    return {nombre: "#" + (valor if len(valor) == 6 else "".join(c * 2 for c in valor))
            for nombre, valor in colores}


NORMAL = _paleta(r":root,\s*:is\(")
OSCURO = _paleta(r':root\[data-tema="oscuro"\] \{')

# (texto, fondo): los pares que usan las páginas. Texto normal: AA pide 4,5 a 1.
TEXTO = [
    ("tinta", "crema"), ("tinta", "superficie"), ("tinta", "arena"), ("tinta", "campo-fondo"),
    ("tinta", "grupo-fondo"), ("tinta", "error-fondo"),
    ("suave", "crema"), ("suave", "superficie"), ("suave", "arena"),
    ("ciruela", "crema"), ("ciruela", "superficie"), ("ciruela", "arena"),
    ("crema", "ciruela"),                                  # los botones: letra crema sobre ciruela
    ("error", "crema"), ("error", "error-fondo"), ("exito", "crema"), ("amarillo", "crema"),
    ("naranja", "crema"), ("sobre-barra", "barra"),        # la barra del menú y el pie
]
# Texto grande, íconos y bordes de los campos: AA pide 3 a 1 (D-06 y WCAG 1.4.11).
GRANDE_Y_BORDES = [("terracota", "crema"), ("terracota", "superficie"), ("campo-borde", "campo-fondo")]


def _luminancia(color):
    canales = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    claro, oscuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def test_te01_los_dos_modos_nombran_los_mismos_colores():
    assert len(NORMAL) >= 20 and set(NORMAL) == set(OSCURO)
    assert NORMAL["ciruela"] == "#572B44" and NORMAL["crema"] == "#FEF9F3"   # la marca no cambia
    assert NORMAL != OSCURO
    # La fórmula, con valores conocidos: negro sobre blanco es 21 a 1; #767676 es el gris AA justo
    assert round(contraste("#000000", "#FFFFFF"), 2) == 21
    assert 4.5 <= contraste("#767676", "#FFFFFF") < 4.6


@pytest.mark.parametrize("paleta", [NORMAL, OSCURO], ids=["normal", "oscuro"])
def test_te02_cada_texto_tiene_contraste_aa_en_los_dos_modos(paleta):
    for texto, fondo in TEXTO:
        assert contraste(paleta[texto], paleta[fondo]) >= 4.5, (texto, fondo)
    for color, fondo in GRANDE_Y_BORDES:
        assert contraste(paleta[color], paleta[fondo]) >= 3, (color, fondo)


def test_te03_las_ilustraciones_y_el_boleto_se_ven_igual_en_los_dos_modos():
    fijas = {parte.strip() for parte in re.search(r":root,\s*:is\(([^)]*)\)", CSS).group(1).split(",")}
    assert {".portada--inmersiva", ".bloque--oscuro", ".travesia", ".pista__parada", ".mapa__svg",
            ".boleto", ".acceso__marca"} <= fijas
    # Lo que las rodea va sobre el fondo de la página y cambia con ella: la leyenda del mapa y el
    # título de las paradas se veían oscuros sobre oscuro cuando se fijaba todo .mapa o .pista.
    assert not {".mapa", ".pista"} & fijas
    # El boleto es papel claro: pone su propia letra, si no heredaría la clara del modo oscuro.
    # (v2.21: su regla vive en boleto.css, que solo carga la página del boleto)
    hoja = (Path(__file__).resolve().parent.parent / "app" / "estaticos" / "css" / "boleto.css")
    boleto = hoja.read_text(encoding="utf-8")
    boleto = boleto[boleto.index(".boleto {"):]
    boleto = boleto[:boleto.index("}")]
    assert "background: var(--superficie)" in boleto and "color: var(--tinta)" in boleto


def test_te04_cada_pagina_pone_el_modo_antes_del_css_y_trae_el_boton(cliente):
    boton = ('<button class="tema-boton" type="button" data-tema-boton aria-pressed="false" '
             'title="Modo oscuro" hidden>')
    for url in ("/", "/salidas", "/mi-reserva", "/cuenta/entrar", "/entrar"):
        html = cliente.get(url).get_data(True)
        cabeza = html.split("</head>", 1)[0]
        # Sin defer y antes del CSS: así la página no se dibuja clara y después se oscurece
        assert re.search(r'<script src="/estaticos/js/tema\.js\?v=[^"]+"></script>', cabeza), url
        assert cabeza.index("js/tema.js") < cabeza.index("css/estilos.css"), url
        # hidden: sin JavaScript no aparece un botón que no haría nada
        assert html.count(boton) == 1, url
    iniciar_sesion(cliente, "admin")
    panel = cliente.get("/panel").get_data(True)
    assert "/estaticos/js/tema.js?v=" in panel and panel.count(boton) == 1


def test_te05_en_ingles_el_boton_dice_dark_mode(cliente):
    cliente.get("/idioma/en")
    html = cliente.get("/").get_data(True)
    assert 'title="Dark mode"' in html and '<span class="visualmente-oculto">Dark mode</span>' in html


def test_te06_el_normal_va_por_defecto_se_recuerda_y_se_imprime_claro(cliente):
    js = cliente.get("/estaticos/js/tema.js").get_data(True)
    # Pasa a oscuro solo si la persona lo eligió: no sigue al sistema operativo
    assert 'localStorage.getItem(CLAVE) === "oscuro"' in js and "prefers-color-scheme" not in js
    assert js.count("try {") == 2 and js.count("catch (e)") == 2   # sin almacenamiento igual funciona
    assert "beforeprint" in js and "afterprint" in js      # el boleto y la lista de pasajeros, claros
    assert 'meta[name="theme-color"]' in js and "aria-pressed" in js
    assert "/*" not in js                                   # baja sin comentarios, como los demás


def test_te07_sin_red_el_modo_elegido_tambien_esta(cliente):
    assert "/estaticos/js/tema.js?v=" in cliente.get("/sw.js").get_data(True)


def test_te08_dos_errores_de_contraste_que_ya_estaban(cliente):
    """Encontrados al revisar los dos modos página por página, y también salían en el normal."""
    animaciones = cliente.get("/estaticos/css/animaciones.css").get_data(True)
    # 1. El botón blanco «Recórrelas navegando el lago» tenía la letra durazno de los enlaces de
    #    la sección oscura: durazno sobre blanco.
    assert ".bloque--oscuro a:not(.boton){color:#FFD9B8}" in animaciones
    # 2. El crédito de la foto de cada ruta (portada) va en letra blanca sobre la foto, pero una
    #    regla del movimiento le ponía fondo crema: blanco sobre crema, no se leía.
    #    v2.21 (observación de dos compañeros): el crédito va sobre la foto en TODAS las tarjetas,
    #    en una sola línea, y el movimiento ya no le cambia el fondo.
    assert ".foto__credito" not in animaciones
    credito = CSS[CSS.index(":is(.ruta-tarjeta, .comunidad-tarjeta, .experiencia, .producto) .foto__credito {"):]
    credito = credito[:credito.index("}")]
    assert "position: absolute" in credito and "color: #fff" in credito and "linear-gradient" in credito
    assert "white-space: nowrap" in credito and "text-overflow: ellipsis" in credito


def test_te09_el_css_baja_sin_los_espacios_que_no_cambian_nada(cliente):
    """El modo oscuro sumaba unos 4 KB a cada página y varias pasaban los 100 KB. Ahora el CSS baja
    compacto, como lo dejaría un minificador; el archivo conserva su formato y sus comentarios."""
    fuente = (b'.a :hover, .b > .c {\r\n  color: red;\r\n  font-family: "Segoe UI", Roboto;\r\n}\n'
              b'/* nota */\n@media (min-width: 48em) {\n  .d { content: "a: b; c"; }\n}\n')
    # Lo que va entre comillas no se toca, y el espacio de «.a :hover» tampoco: ahí separa dos
    # selectores (sin él sería «.a:hover», otra cosa). El de después de los dos puntos sobra.
    assert estaticos.sin_comentarios(fuente, "css") == (
        b'.a :hover,.b > .c{color:red;font-family:"Segoe UI",Roboto}'
        b'@media (min-width:48em){.d{content:"a: b; c"}}')
    servido = cliente.get("/estaticos/css/estilos.css").get_data()
    assert b"\n" not in servido and b"/*" not in servido
    for hoja in ("animaciones", "galeria", "boleto", "contacto", "cuenta", "panel"):     # v2.21
        servido = cliente.get(f"/estaticos/css/{hoja}.css").get_data()
        assert b"\n" not in servido and b"/*" not in servido, hoja
