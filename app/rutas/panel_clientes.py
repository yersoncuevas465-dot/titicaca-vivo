"""Cuentas de cliente en el panel (v2.15): el administrador ve quién se registró y puede
desactivar una cuenta (y volver a activarla). Nunca ve la contraseña.

Las rutas se registran en el blueprint `panel` (url /panel/clientes). Ningún SQL aquí.
"""

from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user

from app.formularios.panel import FormularioAccion
from app.modelos import ErrorNegocio
from app.modelos import cliente as modelo_cliente
from app.rutas.panel import bp
from app.seguridad import ip_cliente, requiere_rol


@bp.route("/clientes")
@requiere_rol("admin")
def clientes():
    return render_template("panel/clientes.html",
                           clientes=modelo_cliente.listar_para_admin(current_user))


@bp.route("/clientes/<int:cliente_id>/<any(activar, desactivar):accion>", methods=["POST"])
@requiere_rol("admin")
def cliente_estado(cliente_id, accion):
    """Activar o desactivar una cuenta con un clic, desde la lista (como D-114)."""
    if not FormularioAccion().validate_on_submit():
        abort(400)
    try:
        correo = modelo_cliente.cambiar_activo(current_user, cliente_id, accion == "activar",
                                               ip_cliente())
    except ErrorNegocio as error:
        flash(error.mensaje, "error")
    else:
        flash(f"Listo: la cuenta {correo} quedó activa." if accion == "activar" else
              f"Listo: la cuenta {correo} quedó desactivada. Ya no puede entrar y pierde la sesión "
              "en su siguiente clic.", "exito")
    return redirect(url_for("panel.clientes"), code=303)
