"""Formularios de la cuenta de cliente (v2.14): crear la cuenta, entrar, mis datos, cambiar o
recuperar la contraseña y borrar la cuenta. Flask-WTF trae el token CSRF; las reglas de cada
dato (correo, país, contraseña) las revisa el modelo (modelos/cliente.py) y salen junto al
campo. Las etiquetas se traducen al inglés con textos.traducir_formulario."""

from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional

from app.formularios import FormularioBase

AYUDA_CLAVE_CLIENTE = "Al menos 10 caracteres, con letras y números y sin espacios."
IDIOMAS = [("es", "Español"), ("en", "English"), ("fr", "Français"), ("pt", "Português")]


def _sin_espacios(valor):
    return valor.strip() if isinstance(valor, str) else valor


def _clave(etiqueta, mensaje, autocompletar, ayuda=None):
    return PasswordField(etiqueta, validators=[DataRequired(mensaje), Length(max=128)],
                         render_kw={"autocomplete": autocompletar}, description=ayuda)


def _correo():
    return StringField("Correo", filters=[_sin_espacios],
                       validators=[DataRequired("Escribe tu correo."), Length(max=120)],
                       render_kw={"autocomplete": "email", "inputmode": "email",
                                  "autocapitalize": "none", "spellcheck": "false"})


class _Perfil(FormularioBase):
    nombres = StringField("Nombres", filters=[_sin_espacios],
                          validators=[DataRequired("Escribe tus nombres."), Length(max=80)],
                          render_kw={"autocomplete": "given-name"})
    apellidos = StringField("Apellidos", filters=[_sin_espacios],
                            validators=[DataRequired("Escribe tus apellidos."), Length(max=80)],
                            render_kw={"autocomplete": "family-name"})
    telefono = StringField("Celular o WhatsApp (opcional)", filters=[_sin_espacios],
                           validators=[Optional(), Length(max=20)],
                           render_kw={"autocomplete": "tel", "inputmode": "tel"})
    nacionalidad = StringField("País (opcional)", filters=[_sin_espacios],
                               validators=[Optional(), Length(max=60)],
                               render_kw={"list": "paises", "autocomplete": "country-name"})


class FormularioCrearCuenta(_Perfil):
    correo = _correo()
    clave = _clave("Contraseña", "Escribe una contraseña.", "new-password", AYUDA_CLAVE_CLIENTE)
    repetir = _clave("Repite la contraseña", "Repite la contraseña.", "new-password")
    acepta = BooleanField("Leí y acepto la política de privacidad")
    # Trampa para robots (como en Contacto y Grupos): una persona no la ve ni la llena
    sitio_web = StringField("Deja este campo vacío", validators=[Optional()],
                            render_kw={"autocomplete": "off", "tabindex": "-1"})
    enviar = SubmitField("Crear mi cuenta")


class FormularioEntrarCliente(FormularioBase):
    correo = _correo()
    clave = _clave("Contraseña", "Escribe tu contraseña.", "current-password")
    enviar = SubmitField("Entrar")


class FormularioMisDatos(_Perfil):
    idioma = SelectField("Idioma de la página y de los correos", choices=IDIOMAS)
    enviar = SubmitField("Guardar mis datos")


class FormularioCambiarClave(FormularioBase):
    actual = _clave("Contraseña actual", "Escribe tu contraseña actual.", "current-password")
    nueva = _clave("Contraseña nueva", "Escribe la contraseña nueva.", "new-password",
                   AYUDA_CLAVE_CLIENTE)
    repetir = _clave("Repite la contraseña nueva", "Repite la contraseña nueva.", "new-password")
    enviar = SubmitField("Cambiar mi contraseña")


class FormularioOlvide(FormularioBase):
    correo = _correo()
    enviar = SubmitField("Enviarme el enlace")


class FormularioNuevaClave(FormularioBase):
    nueva = _clave("Contraseña nueva", "Escribe la contraseña nueva.", "new-password",
                   AYUDA_CLAVE_CLIENTE)
    repetir = _clave("Repite la contraseña nueva", "Repite la contraseña nueva.", "new-password")
    enviar = SubmitField("Guardar la contraseña nueva")


class FormularioBorrarCuenta(FormularioBase):
    clave = _clave("Tu contraseña", "Escribe tu contraseña.", "current-password")
    entiendo = BooleanField("Entiendo que mi cuenta se borra para siempre",
                            validators=[DataRequired("Marca la casilla para confirmar.")])
    enviar = SubmitField("Borrar mi cuenta")
