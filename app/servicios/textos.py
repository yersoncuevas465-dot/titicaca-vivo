"""Textos del turista en español, inglés, francés y portugués (sección 8.9; v2.21: más idiomas,
observación de un compañero). El panel queda solo en español.

La clave del diccionario es el texto en español: así las plantillas se leen en español
(`{{ t('Salidas de hoy') }}`) y, si a un texto le falta su traducción, se muestra en
español, nunca una clave rara. Los datos que vienen de la base (nombres de rutas,
comunidades, descripciones) quedan como están: no tienen columna en inglés (D-87).

- t(texto, **valores): traduce un texto de la interfaz. Con valores, los pone en {marcas}
  y los escapa (Markup), salvo que ya sean Markup (por ejemplo, fuerte(...)).
- mensaje(texto): traduce un mensaje que viene del modelo; si tiene partes variables
  (números, códigos), lo reconoce con un patrón.
"""

from contextlib import contextmanager

from flask import g, has_app_context
from markupsafe import Markup, escape

from app.servicios import textos_en, textos_fr, textos_pt

# Los idiomas de las páginas del turista, en el orden del selector: código → su nombre
IDIOMAS = {"es": "Español", "en": "English", "fr": "Français", "pt": "Português"}
# El diccionario y los patrones de cada idioma (la clave siempre es el texto en español). Desde la
# v2.22 el francés y el portugués tienen todas las frases del inglés (la prueba ob15 lo revisa); el
# inglés queda debajo por si un día falta una: mejor que en español para quien no lo habla.
DICCIONARIOS = {"en": (textos_en.EN, textos_en.PATRONES),
                "fr": ({**textos_en.EN, **textos_fr.FR}, textos_fr.PATRONES + textos_en.PATRONES),
                "pt": ({**textos_en.EN, **textos_pt.PT}, textos_pt.PATRONES + textos_en.PATRONES)}
SIN_TRADUCCION = ({}, [])
# Cómo lo lee el personal en el panel (en español)
EN_ESPANOL = {"es": "español", "en": "inglés", "fr": "francés", "pt": "portugués"}
# Separador de miles de cada idioma (3 812 · 3,812 · 3 812 · 3.812)
MILES = {"en": ",", "fr": "\u202f", "pt": "."}


def idioma():
    """'es', 'en', 'fr' o 'pt'. Fuera de una petición (o en el panel) siempre 'es'."""
    if not has_app_context():
        return "es"
    return g.get("idioma", "es")


def _diccionario():
    return DICCIONARIOS.get(idioma(), SIN_TRADUCCION)


def t(texto, **valores):
    traducido = _diccionario()[0].get(texto, texto)
    if valores:
        # Seguro: el texto se escapa primero y format() escapa cada valor que no sea Markup.
        return Markup(escape(traducido)).format(**valores)  # noqa: S704
    return traducido


def texto_plano(texto, **valores):
    """v2.16: como t(), pero para un correo o un mensaje de WhatsApp: texto plano, sin HTML.
    (t() escapa los valores: un apellido como O'Brien saldría O&#39;Brien en el correo.)"""
    traducido = _diccionario()[0].get(texto, texto)
    return traducido.format(**valores) if valores else traducido


@contextmanager
def en_idioma(codigo):
    """v2.16: por un momento, los textos y las fechas en el idioma `codigo` ('es', 'en'...). Así un
    correo sale en el idioma en que el turista reservó, aunque lo dispare el operador."""
    anterior = g.get("idioma")
    g.idioma = codigo if codigo in IDIOMAS else "es"
    try:
        yield
    finally:
        if anterior is None:
            g.pop("idioma", None)
        else:
            g.idioma = anterior


def fuerte(valor):
    """<strong>valor</strong> con el valor escapado: para resaltar un dato dentro de t()."""
    return Markup("<strong>{}</strong>").format(valor)


def contador(numero):
    """v2.12: una cifra que cuenta desde 0 al aparecer (js/animaciones.js). Va dentro de t() sin
    romper la traducción; sin JavaScript queda el número, con su separador: 3 812 o 3,812."""
    separador = MILES.get(idioma(), " ")
    return Markup('<span class="cifra" data-contador="{}">{}</span>').format(
        int(numero), f"{int(numero):,}".replace(",", separador))


def mensaje(texto):
    """Traduce un mensaje del modelo (texto fijo o con partes variables)."""
    if idioma() == "es" or not texto:
        return texto
    diccionario, patrones = _diccionario()
    if texto in diccionario:
        return diccionario[texto]
    for patron, plantilla in patrones:
        encontrado = patron.fullmatch(texto)
        if encontrado:
            return plantilla.format(*encontrado.groups())
    return texto


def traducir_formulario(formulario):
    """Etiquetas, ayudas, opciones y errores de un formulario WTForms (y sus subformularios)."""
    if idioma() == "es":
        return formulario
    for campo in formulario:
        if hasattr(campo, "entries"):                  # FieldList: cada entrada es un formulario
            for entrada in campo.entries:
                traducir_formulario(entrada.form)
            continue
        campo.label.text = t(campo.label.text)
        if campo.description:
            campo.description = t(campo.description)
        if getattr(campo, "choices", None):
            campo.choices = [(valor, t(etiqueta) if isinstance(etiqueta, str) else etiqueta)
                             for valor, etiqueta in campo.choices]
        campo.errors = [mensaje(e) for e in campo.errors]
    return formulario
