"""Frente nuevo (27/11/2026): la portada a lo ancho con la foto de Luquina Chico y movimiento al bajar,
solo con CSS: la CSP no deja scripts en línea y así no se suma JavaScript a ninguna página.
"""

import re


def test_fr01_la_portada_es_una_foto_a_lo_ancho_con_su_credito_y_dos_botones(cliente):
    html = cliente.get("/").get_data(True)
    # La misma foto de la marca de agua de esta página: ya se descargaba, no pesa más.
    assert re.search(r'<img class="portada__fondo" src="/estaticos/img/fondos/luquina-chico\.webp\?v='
                     r'[^"]+" alt="" width="960" height="600" fetchpriority="high"', html)
    assert 'class="portada__credito"' in html and "Murray Foubister" in html
    assert 'class="boton boton--claro" href="/salidas"' in html and 'href="#titulo-rutas"' in html


def test_fr02_el_movimiento_respeta_reducir_movimiento_y_navegadores_sin_soporte(cliente):
    css = cliente.get("/estaticos/css/animaciones.css").get_data(True)
    antes, movimiento = css.split("@media (prefers-reduced-motion: no-preference)", 1)
    assert "animation" not in antes                       # fuera de ese bloque nada se mueve
    assert "@supports (animation-timeline: view())" in movimiento   # al bajar: solo donde existe


def test_fr03_solo_las_paginas_publicas_cargan_el_movimiento(cliente, salida_prueba):
    assert "/estaticos/css/animaciones.css" in cliente.get("/").get_data(True)
    assert "/estaticos/css/animaciones.css" in cliente.get("/comunidades").get_data(True)
    # El formulario de reserva es la página más pesada (hasta 10 pasajeros): sin animaciones.
    formulario = cliente.get(f"/salidas/{salida_prueba()}/reservar").get_data(True)
    assert "/estaticos/css/animaciones.css" not in formulario
