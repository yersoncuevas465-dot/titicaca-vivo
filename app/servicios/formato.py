"""Filtros de Jinja para mostrar fechas, dinero y estados, sin depender del locale de Windows.

En las páginas del turista salen en español o en inglés (textos.idioma()); en el panel, en español.
"""

import re
from decimal import ROUND_HALF_UP, Decimal

from markupsafe import Markup

from app.modelos.producto import CATEGORIAS as CATEGORIAS_PRODUCTO
from app.servicios import paises, privacidad, textos
from app.servicios.textos import t

DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
DIAS_LARGOS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")
MESES_LARGOS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                "setiembre", "octubre", "noviembre", "diciembre")
# v2.21: francés y portugués (observación de un compañero)
NOMBRES_FECHA = {
    "fr": (("lun", "mar", "mer", "jeu", "ven", "sam", "dim"),
           ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"),
           ("janv", "févr", "mars", "avr", "mai", "juin", "juil", "août", "sept", "oct", "nov",
            "déc"),
           ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
            "octobre", "novembre", "décembre")),
    "pt": (("seg", "ter", "qua", "qui", "sex", "sáb", "dom"),
           ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira",
            "sábado", "domingo"),
           ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"),
           ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
            "setembro", "outubro", "novembro", "dezembro")),
}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
LONG_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LONG_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December")

ESTADOS_PUBLICOS = {
    "disponible": "Disponible",
    "pocos_cupos": "Pocos cupos",
    "llena": "Llena",
    "suspendida": "Suspendida",
    "zarpo": "Zarpó",
    "finalizada": "Finalizada",          # v2.21: ya volvió a Puno (antes seguía diciendo «Zarpó»)
    "cancelada": "Cancelada",
}
# v2.21: estados en los que la salida ya no recibe reservas por el tiempo: no se muestran cupos
YA_SALIO = ("zarpo", "finalizada")

ESTADOS_RESERVA = {
    "pendiente_pago": "Pendiente de pago",
    "confirmada": "Confirmada (pagas en el muelle)",
    "pagada": "Pagada",
    "abordada": "Abordada",
    "cancelada": "Cancelada",
    "vencida": "Vencida (no se pagó a tiempo)",
    "no_show": "No se presentó",
}
METODOS_PAGO = {"yape": "Yape", "plin": "Plin", "muelle": "En el muelle",
                "efectivo_muelle": "Efectivo en el muelle", "transferencia": "Transferencia",
                "pos": "Tarjeta (POS)", "paypal": "Tarjeta o PayPal"}
ESTADOS_PAGO = {"reportado": "Por verificar", "verificado": "Verificado", "rechazado": "Rechazado"}

# v2.21: el tipo de documento como lo lee el turista (la base guarda el código)
TIPOS_DOCUMENTO = {"DNI": "DNI", "CE": "CE", "PASAPORTE": "Pasaporte", "CEDULA": "Cédula"}
NIVELES_ALERTA = {"verde": "Verde", "amarillo": "Amarilla", "naranja": "Naranja", "rojo": "Roja"}
TIPOS_ALERTA = {"oleaje": "Oleaje", "tormenta": "Tormenta", "helada": "Helada",
                "neblina": "Neblina", "granizo": "Granizo", "otro": "Aviso"}
# v2.22: quién dio la alerta, como lo lee la persona (la base guarda «Capitania», sin tilde)
FUENTES_ALERTA = {"Capitania": "Capitanía"}
IDIOMAS = {"quechua": "Quechua", "aimara": "Aimara"}
# Acciones de la bitácora (RN-14) en palabras, para el panel del admin. La base guarda el código.
ACCIONES_BITACORA = {
    "inicio_sesion": "Inicio de sesión",
    "cierre_sesion": "Cierre de sesión",
    "intento_fallido": "Intento fallido de entrar",
    "recuperacion_solicitada": "Pidió recuperar la contraseña",
    "contrasena_restablecida": "Contraseña restablecida",
    "contrasena_cambiada": "Cambió su contraseña",
    "contacto_actualizado": "Cambió su correo o celular",
    "usuario_activado": "Activó un usuario",
    "usuario_desactivado": "Desactivó un usuario",
    "bitacora_exportada": "Exportó la bitácora",
    "respaldo_creado": "Respaldo creado",
    "respaldo_descargado": "Respaldo descargado",
    "respaldo_restaurado": "Base restaurada desde un respaldo",
    "reporte_general_descargado": "Descargó el reporte general",
    "creacion": "Creación",
    "edicion": "Edición",
    "borrado": "Borrado",
    "cambio_estado": "Cambio de estado",
    "pago_reportado": "Pago reportado",
    "cobro_muelle": "Cobro en el muelle",
    "pago_en_linea": "Pago en línea (tarjeta o PayPal), verificado por la pasarela",   # v2.21
    "abordaje": "Abordaje",
    "asignacion": "Familia asignada",
    "reasignacion": "Familia reasignada",
    "sin_familia": "Reserva sin familia",
    "suspension_por_alerta": "Suspensión por alerta",
    "reprogramacion": "Reprogramación",
    "devolucion_solicitada": "Devolución pedida",
    "reserva_por_correo": "El titular pidió su reserva por correo",
    "reserva_por_whatsapp": "El titular pidió su reserva por WhatsApp",          # v2.21
    "codigos_recuperados": "Se enviaron códigos perdidos al titular",             # v2.21
    "devolucion_atendida": "Devolución atendida",
    "mensaje_contacto": "Mensaje de contacto recibido",
    "reclamacion": "Hoja de reclamación registrada",
    "reclamacion_respondida": "Hoja de reclamación respondida",
    "cotizacion_grupo": "Cotización de grupo pedida",
    # Cuentas de cliente (v2.14): las hace el turista; activar y desactivar, el admin (v2.15).
    "cliente_registrado": "Cliente: creó su cuenta",
    "cliente_correo_confirmado": "Cliente: confirmó su correo",
    "cliente_ingreso": "Cliente: entró a su cuenta",
    "cliente_salida": "Cliente: salió de su cuenta",
    "cliente_datos": "Cliente: cambió sus datos",
    "cliente_contrasena_cambiada": "Cliente: cambió su contraseña",
    "cliente_pidio_clave": "Cliente: pidió recuperar la contraseña",
    "cliente_contrasena_restablecida": "Cliente: restableció su contraseña",
    "cliente_eliminado": "Cliente: borró su cuenta",
    "cliente_activado": "Activó una cuenta de cliente",
    "cliente_desactivado": "Desactivó una cuenta de cliente",
}
# En la tabla de la bitácora, de estas acciones solo se muestran estos datos: la hoja de
# reclamación completa (con el DNI y el domicilio) está en el libro del panel y en la descarga.
DETALLE_CORTO = {"reclamacion": ("numero", "tipo"), "reclamacion_respondida": ("numero",)}
SENALES = {"buena": "Buena señal", "debil": "Señal débil", "sin_senal": "Sin señal"}
SERVICIOS = {"desayuno": "Desayuno", "almuerzo": "Almuerzo", "cena": "Cena",
             "vestimenta": "Vestimenta típica", "taller_textil": "Taller textil"}


def _ingles():
    return textos.idioma() == "en"


def _nombres():
    """(días, días largos, meses, meses largos) del idioma de la página: es, fr o pt."""
    return NOMBRES_FECHA.get(textos.idioma(), (DIAS, DIAS_LARGOS, MESES, MESES_LARGOS))


def fecha_corta(valor):
    """lun 19 oct (en inglés: Mon Oct 19; en francés: lun 19 oct; en portugués: seg 19 out)"""
    if valor is None:
        return ""
    if _ingles():
        return f"{DAYS[valor.weekday()]} {MONTHS[valor.month - 1]} {valor.day}"
    dias, _, meses, _ = _nombres()
    return f"{dias[valor.weekday()]} {valor.day} {meses[valor.month - 1]}"


def hora(valor):
    """14:00"""
    return valor.strftime("%H:%M") if valor is not None else ""


def fecha_larga(valor):
    """martes 20 de octubre (en inglés: Tuesday, October 20)"""
    if valor is None:
        return ""
    if _ingles():
        return f"{LONG_DAYS[valor.weekday()]}, {LONG_MONTHS[valor.month - 1]} {valor.day}"
    _, dias, _, meses = _nombres()
    if textos.idioma() == "fr":                       # mardi 20 octobre
        return f"{dias[valor.weekday()]} {valor.day} {meses[valor.month - 1]}"
    if textos.idioma() == "pt":                       # terça-feira, 20 de outubro
        return f"{dias[valor.weekday()]}, {valor.day} de {meses[valor.month - 1]}"
    return f"{dias[valor.weekday()]} {valor.day} de {meses[valor.month - 1]}"


def mes_y_anio(valor):
    """oct 2026 (en inglés: Oct 2026)"""
    if valor is None:
        return ""
    return f"{(MONTHS if _ingles() else _nombres()[2])[valor.month - 1]} {valor.year}"


def inicial_mayuscula(texto):
    """Como capitalize, pero sin pasar el resto a minúscula ("Tuesday, October 20")."""
    texto = str(texto or "")
    return texto[:1].upper() + texto[1:]


def duracion(horas):
    """3 h · 9 h 30 min · 2 días (las rutas con noche duran más de 24 h)"""
    if horas is None:
        return ""
    minutos = round(float(horas) * 60)
    if minutos >= 24 * 60:
        dias = -(-minutos // (24 * 60))
        palabra = {"en": "days", "fr": "jours", "pt": "dias"}.get(textos.idioma(), "días")
        return f"{dias} {palabra}"
    h, m = divmod(minutos, 60)
    return f"{h} h" + (f" {m} min" if m else "")


def servicios(valor):
    """'desayuno,cena' → ['Desayuno', 'Cena'] (el SET de MariaDB llega como texto con comas)"""
    if not valor:
        return []
    return [t(SERVICIOS.get(s, s)) for s in str(valor).split(",") if s]


def lengua(comunidad):
    """v2.21 (observación de una compañera): el idioma de la comunidad y, si su pueblo es otro,
    los dos: «Uro (habla aimara)»; si no, «Quechua» o «Aimara», como antes."""
    idioma = t(IDIOMAS.get(comunidad.get("idioma_originario"), comunidad.get("idioma_originario")))
    if comunidad.get("pueblo"):
        return t("{pueblo} (habla {idioma})", pueblo=t(comunidad["pueblo"]), idioma=idioma.lower())
    return idioma


def precio(valor):
    """v2.21: el precio de un pasajero; 0 es «Gratis» (el menor de 3 años), no «S/ 0,00»."""
    if valor is not None and Decimal(valor) == 0:
        return t("Gratis")
    return soles(valor)


def lineas(texto):
    """v2.21: 'Lancha\nGuía' → ['Lancha', 'Guía'] (qué incluye una ruta), cada una traducida."""
    return [t(linea.strip()) for linea in (texto or "").splitlines() if linea.strip()]


def fecha_hora(valor):
    """lun 19 oct, 14:00"""
    return f"{fecha_corta(valor)}, {hora(valor)}" if valor is not None else ""


def estado_reserva(valor):
    return t(ESTADOS_RESERVA.get(valor, valor))


def estado_visible(reserva):
    """El estado que se muestra de una reserva: si esperaba un pago y su plazo ya pasó, es
    «vencida» aunque la tarea automática (cada 5 minutos) todavía no la haya marcado (RN-05)."""
    if reserva.get("estado") == "pendiente_pago" and reserva.get("vigente") == 0:
        return "vencida"
    return reserva.get("estado")


def detalle_bitacora(detalle, accion):
    """Los pares (clave, valor) del detalle que muestra la tabla de la bitácora."""
    claves = DETALLE_CORTO.get(accion)
    if claves is None:
        return list(detalle.items())
    return [(clave, detalle[clave]) for clave in claves if clave in detalle]


def soles(valor):
    """Formato peruano: S/ 1 250,00 (espacio que no se corta entre miles, coma decimal)."""
    if valor is None:
        return ""
    texto = f"{Decimal(valor):,.2f}"                       # 1,250.00 (estilo inglés)
    texto = texto.replace(",", "\u00a0").replace(".", ",")   # → 1 250,00
    return f"S/ {texto}"


def porcentaje(valor):
    """25.0 → '25 %'; 33.3 → '33,3 %' (el espacio antes de % no se corta)."""
    if valor is None:
        return ""
    texto = f"{Decimal(valor):f}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    return f"{texto.replace('.', ',')}\u00a0%"


def numero(valor, decimales=None):
    """Un número al estilo peruano: 3.461 → '3,461'; 1250 → '1 250'. Con decimales,
    redondea: numero(4.56, 1) → '4,6'. Para el tipo de cambio y el promedio de reseñas."""
    if valor is None:
        return ""
    valor = Decimal(str(valor))
    if decimales is not None:
        valor = valor.quantize(Decimal(1).scaleb(-decimales), ROUND_HALF_UP)
    entero, _, fraccion = f"{valor:,f}".partition(".")
    entero = entero.replace(",", "\u00a0")
    return f"{entero},{fraccion}" if fraccion else entero


def dolares(valor, cambio):
    """S/ 80.00 con el tipo de cambio de SUNAT (venta 3.461) → 'US$ 23' (aproximado)."""
    if valor is None or not cambio:
        return ""
    redondo = (Decimal(valor) / cambio["venta"]).quantize(Decimal("1"), ROUND_HALF_UP)
    return f"US$ {redondo:,}".replace(",", "\u00a0")              # US$ 1 156


_SANGRIA_ENTRE_ETIQUETAS = re.compile(r">\s*\n\s*<")


def compacto(html):
    """v2.11: quita el salto de línea y la sangría entre dos etiquetas. Solo para bloques donde ese
    espacio no se ve (tarjetas en grilla o en flex): así la portada sigue bajo los 100 KB."""
    # El bloque ya viene escapado por Jinja (es la plantilla ya armada): solo se quitan espacios.
    return Markup(_SANGRIA_ENTRE_ETIQUETAS.sub("><", str(html)))  # noqa: S704


def registrar(app):
    app.jinja_env.filters.update(
        compacto=compacto,
        fecha_corta=fecha_corta, fecha_larga=fecha_larga, hora=hora, fecha_hora=fecha_hora,
        mes_y_anio=mes_y_anio, inicial_mayuscula=inicial_mayuscula,
        soles=soles, porcentaje=porcentaje, numero=numero, dolares=dolares, duracion=duracion,
        precio=precio, lengua=lengua, lineas=lineas,
        servicios=servicios,
        detalle_bitacora=detalle_bitacora,
        categoria_producto=lambda v: t(CATEGORIAS_PRODUCTO.get(v, v)),     # v2.9
        # Las etiquetas pasan por t(): en el panel quedan en español; al turista, en su idioma.
        estado_publico=lambda v: t(ESTADOS_PUBLICOS.get(v, v)),
        nivel_alerta=lambda v: t(NIVELES_ALERTA.get(v, v)),
        tipo_alerta=lambda v: t(TIPOS_ALERTA.get(v, v)),
        fuente_alerta=lambda v: t(FUENTES_ALERTA.get(v, v)),
        idioma=lambda v: t(IDIOMAS.get(v, v)),
        accion_bitacora=lambda v: ACCIONES_BITACORA.get(v, v),
        senal=lambda v: t(SENALES.get(v, v)),
        estado_reserva=estado_reserva,
        metodo_pago=lambda v: t(METODOS_PAGO.get(v, v)),
        tipo_documento=lambda v: t(TIPOS_DOCUMENTO.get(v, v)),
        estado_pago=lambda v: t(ESTADOS_PAGO.get(v, v)),
        pais=paises.nombre,
        oculta_nombre=privacidad.nombre, oculta_documento=privacidad.documento,
        oculta_telefono=privacidad.telefono, oculta_correo=privacidad.correo,
    )
