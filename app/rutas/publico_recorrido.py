"""«Navega el lago» (v2.13): el recorrido 3D por las comunidades.

Un capítulo por comunidad activa, en el orden de una vuelta por el lago desde Puno (sigue sus
coordenadas en la base). Cada capítulo trae los mismos datos de /experiencias (visita, noche
con una familia, taller, familias), su foto y el enlace a sus próximas salidas. La escena 3D la
dibuja js/recorrido.js con la geografía del mapa (servicios/mapa.py).

Las rutas se registran en el blueprint `publico`. Ningún SQL aquí.
"""

from flask import render_template

from app.modelos import comunidad
from app.rutas.publico import bp
from app.servicios import mapa

# El viaje: de Puno a los Uros, por la orilla sur hasta Luquina Chico y Taquile, al norte a
# Amantaní y Ticonata, y de vuelta por la punta de Capachica (Llachón).
ORDEN = ("uros", "luquina-chico", "taquile", "amantani", "ticonata", "llachon")

# Una frase por comunidad (la plantilla la traduce con t(): están en textos_en.py)
FRASES = {
    "uros": "Islas que flotan, tejidas a mano con totora.",
    "luquina-chico": "Chacras, pastos y la vida del campo a orillas del lago.",
    "taquile": "Andenes de piedra y un arte textil que la UNESCO reconoce.",
    "amantani": "Dos cumbres sagradas, Pachamama y Pachatata, y el mejor atardecer.",
    "ticonata": "Una isla pequeña que recibe al visitante en comunidad.",
    "llachon": "Casas de adobe y eucaliptos en la punta de Capachica.",
}


@bp.route("/recorrido")
def recorrido():
    por_slug = {c["slug"]: c for c in comunidad.experiencias()}
    # Primero las del viaje, en su orden; si el operador agrega otra comunidad, va al final
    orden = [s for s in ORDEN if s in por_slug] + sorted(set(por_slug) - set(ORDEN))
    capitulos = [{**por_slug[s], "frase": FRASES.get(s)} for s in orden]
    # sin_animaciones: esta página trae su propio movimiento (js/recorrido.js) y no carga el de
    # las demás (cursor, menú animado): así el lago en 3D entra en los 100 KB por página.
    return render_template("publico/recorrido.html", capitulos=capitulos, sin_animaciones=True,
                           lago=mapa.para_el_lago_3d(comunidad.listar_publicas()))
