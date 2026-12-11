"""v2.21 (observación de un compañero): el aviso oficial de cada alerta, para que el turista lo
verifique en la fuente.

Si el operador pegó el enlace del aviso al registrar la alerta, se usa ese. Si no, la página de
avisos de la fuente (direcciones revisadas el 10/12/2026). La agencia y la comunidad no tienen
una página de avisos: sus alertas van sin enlace.
"""

PAGINAS = {
    "SENAMHI": ("https://www.senamhi.gob.pe/?p=aviso-meteorologico", "Ver los avisos de SENAMHI"),
    "Capitania": ("https://www.dicapi.mil.pe/", "Ver la página de la Capitanía (DICAPI)"),
}


def aviso_oficial(alerta):
    """{'url', 'texto'} del aviso oficial de la alerta, o None si no tiene."""
    if alerta.get("enlace"):
        return {"url": alerta["enlace"], "texto": "Ver el aviso oficial"}
    pagina = PAGINAS.get(alerta.get("fuente"))
    return {"url": pagina[0], "texto": pagina[1]} if pagina else None
