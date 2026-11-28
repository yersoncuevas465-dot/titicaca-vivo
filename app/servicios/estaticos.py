"""v2.12: el CSS y el JavaScript propios se sirven sin sus comentarios.

Los archivos conservan los comentarios (explican las decisiones), pero el navegador no los
necesita: quitarlos es lo que haría un minificador, sin herramientas extra. Así cada página baja
varios KB y sigue bajo los 100 KB con el frente animado. Las reglas son conservadoras:

- CSS: se quitan los comentarios /* ... */ (ningún .css lleva «/*» dentro de un texto).
- JavaScript: solo los comentarios que ocupan su propia línea y la sangría del comienzo de cada
  línea. Un // al final de una línea de código se deja (podría ser parte de un texto, como
  "https://"). Ningún .js del proyecto tiene textos de varias líneas, así que la sangría sobra.
"""

import re
from functools import lru_cache

from flask import request

_COMENTARIO_CSS = re.compile(rb"/\*.*?\*/[ \t]*\n?", re.S)
_BLOQUE_JS = re.compile(rb"^[ \t]*/\*.*?\*/[ \t]*\r?\n", re.S | re.M)
_LINEA_JS = re.compile(rb"^[ \t]*//[^\n]*\n", re.M)
_SANGRIA = re.compile(rb"^[ \t]+", re.M)


@lru_cache(maxsize=32)
def sin_comentarios(contenido: bytes, tipo: str) -> bytes:
    """El archivo sin comentarios (se calcula una vez por versión de cada archivo)."""
    if tipo == "css":
        return _COMENTARIO_CSS.sub(b"", contenido)
    return _SANGRIA.sub(b"", _LINEA_JS.sub(b"", _BLOQUE_JS.sub(b"", contenido)))


def registrar(app):
    @app.after_request
    def estaticos_sin_comentarios(respuesta):
        # Solo los .css y .js de /estaticos con su contenido completo (un 304 no lleva cuerpo)
        tipo = request.path.rsplit(".", 1)[-1]
        if request.endpoint == "static" and respuesta.status_code == 200 and tipo in ("css", "js"):
            respuesta.direct_passthrough = False
            respuesta.set_data(sin_comentarios(respuesta.get_data(), tipo))
        return respuesta
