"""El separador de sentencias SQL, los comandos `flask bd ...` y `flask salidas programar`."""

import re
from datetime import timedelta
from itertools import combinations

import pytest

from app import bd, crear_app
from app.config import Config, ConfigPruebas
from tests.conftest import actor, consultar_valor, ejecutar_y_confirmar


def test_separa_sentencias_simples():
    assert bd.dividir_sentencias("SELECT 1;\nSELECT 2;") == ["SELECT 1", "SELECT 2"]


def test_no_corta_en_un_punto_y_coma_dentro_de_un_texto():
    sql = "INSERT INTO t VALUES ('a;b', \"c;d\", 'it''s; ok', 'barra \\'; sigue');SELECT 2;"
    assert bd.dividir_sentencias(sql) == [
        "INSERT INTO t VALUES ('a;b', \"c;d\", 'it''s; ok', 'barra \\'; sigue')", "SELECT 2"]


def test_quita_comentarios_pero_no_los_que_estan_dentro_de_un_texto():
    sql = "-- comentario;\nSELECT '--no;' AS a; # otro;\n/* bloque; */ SELECT 3;"
    assert bd.dividir_sentencias(sql) == ["SELECT '--no;' AS a", "SELECT 3"]


def test_respeta_delimiter_para_triggers():
    sql = (
        "DROP TRIGGER IF EXISTS x;\n"
        "DELIMITER $$\n"
        "CREATE TRIGGER x BEFORE INSERT ON t FOR EACH ROW\nBEGIN\n  SET @a = 1;\n  SET @b = 2;\nEND$$\n"
        "DELIMITER ;\n"
        "SELECT 1;\n"
    )
    sentencias = bd.dividir_sentencias(sql)
    assert len(sentencias) == 3
    assert sentencias[1].startswith("CREATE TRIGGER x") and "SET @b = 2;" in sentencias[1]
    assert sentencias[2] == "SELECT 1"


def test_los_scripts_reales_se_dividen_bien():
    carpeta = Config.CARPETA_SQL
    conteo = {
        nombre: len(bd.dividir_sentencias((carpeta / nombre).read_text(encoding="utf-8")))
        for nombre in bd.ORDEN_SCRIPTS
    }
    # 02: 3 SET + 2 vistas + 5 DROP + 4 triggers + 1 procedimiento
    assert conteo["02_vistas_triggers.sql"] == 15
    assert all(n > 0 for n in conteo.values())


def test_flask_bd_contar(app):
    resultado = app.test_cli_runner().invoke(args=["bd", "contar"])
    assert resultado.exit_code == 0
    assert "22 tablas" in resultado.output


def test_flask_bd_reiniciar_recrea_la_base_de_pruebas(app):
    resultado = app.test_cli_runner().invoke(args=["bd", "reiniciar", "--si"])
    assert resultado.exit_code == 0, resultado.output
    assert "03_datos.sql" in resultado.output
    assert "reserva_pasajero       58" in resultado.output


def test_flask_bd_reiniciar_se_niega_en_produccion():
    class ConfigProduccion(ConfigPruebas):
        ENTORNO = "produccion"

    resultado = crear_app(ConfigProduccion).test_cli_runner().invoke(args=["bd", "reiniciar", "--si"])
    assert resultado.exit_code != 0
    assert "producción" in resultado.output


def test_flask_bd_reiniciar_pide_confirmacion(app):
    resultado = app.test_cli_runner().invoke(args=["bd", "reiniciar"], input="n\n")
    assert resultado.exit_code != 0
    assert "BORRARÁ" in resultado.output


def test_nombre_de_base_invalido_se_rechaza():
    import pytest

    with pytest.raises(ValueError):
        bd.reiniciar_base(ConfigPruebas.__dict__ | {"BD_NOMBRE": "x`; DROP DATABASE mysql; --"})


# --- Salidas de la demostración (v2.15) ----------------------------------------------------------

@pytest.fixture
def ultima_salida_antes(app):
    """El id de la última salida antes de la prueba. Al final se borran las que se programaron."""
    ultima = consultar_valor(app, "SELECT COALESCE(MAX(id), 0) FROM salida")
    yield ultima
    ejecutar_y_confirmar(app, "DELETE FROM salida WHERE id > %s", (ultima,))


def _salidas(app):
    with app.app_context():
        # Devuelve todas las salidas con su día, horario, tripulación, estado y si la ruta tiene
        # noche en la comunidad.
        return bd.consultar(
            """
            SELECT s.id, s.ruta_id, DATE(s.fecha_hora_zarpe) AS dia, s.fecha_hora_zarpe,
                   s.fecha_hora_retorno, s.embarcacion_id, s.capitan_id, s.guia_id, s.cupo,
                   s.estado, s.creada_por, r.incluye_pernocte
            FROM salida s
            JOIN ruta r ON r.id = s.ruta_id
            ORDER BY s.id
            """
        )


def _programar(app, dias):
    resultado = app.test_cli_runner().invoke(args=["salidas", "programar", "--dias", str(dias)])
    assert resultado.exit_code == 0, resultado.output
    encontrado = re.search(rf"Listo: (\d+) salidas nuevas en los próximos {dias} días",
                           resultado.output)
    assert encontrado, resultado.output
    return int(encontrado.group(1))


def test_flask_salidas_programar_llena_los_proximos_dias_sin_tocar_lo_que_habia(
        app, ultima_salida_antes):
    # En Railway la base dura y la semilla solo trae salidas hasta 3 días después de cargarla:
    # sin este comando, a la semana la demostración se quedaba sin salidas.
    antes = _salidas(app)
    creadas = _programar(app, 10)
    despues = _salidas(app)
    nuevas = [s for s in despues if s["id"] > ultima_salida_antes]
    assert creadas == len(nuevas) > 0
    assert despues[:len(antes)] == antes                            # lo que había no cambió
    assert all(s["estado"] == "programada" and s["creada_por"] == 2 for s in nuevas)

    hoy = consultar_valor(app, "SELECT CURDATE()")
    vigentes = [s for s in despues if s["estado"] not in ("cancelada", "suspendida")
                and hoy <= s["dia"] <= hoy + timedelta(days=10)]
    # Desde mañana cada día tiene salida, y todas las rutas activas tienen su turno: también las
    # de noche en la comunidad (con dos capitanes, copiar cada ruta tal cual las dejaba fuera).
    assert {s["dia"] for s in vigentes} >= {hoy + timedelta(days=n) for n in range(1, 11)}
    activas = consultar_valor(app, "SELECT GROUP_CONCAT(id ORDER BY id) FROM ruta WHERE activa = 1")
    assert sorted({s["ruta_id"] for s in nuevas}) == [int(i) for i in activas.split(",")]
    # Una ruta no sale dos veces el mismo día por el comando, y zarpa una noche por día como mucho.
    for nueva in nuevas:
        assert [s["id"] for s in despues
                if (s["ruta_id"], s["dia"]) == (nueva["ruta_id"], nueva["dia"])] == [nueva["id"]]
    for dia in {s["dia"] for s in vigentes}:
        assert sum(s["incluye_pernocte"] for s in vigentes if s["dia"] == dia) <= 1, dia
    # Las reglas del panel (RN-07): ni la lancha ni una persona van en dos salidas a la vez.
    for a, b in combinations(vigentes, 2):
        if a["fecha_hora_zarpe"] < b["fecha_hora_retorno"] and b["fecha_hora_zarpe"] < a["fecha_hora_retorno"]:
            assert a["embarcacion_id"] != b["embarcacion_id"], (a["id"], b["id"])
            personas = {a["capitan_id"], a["guia_id"]} - {None}
            assert not personas & {b["capitan_id"], b["guia_id"]}, (a["id"], b["id"])
    # Cada una queda en la bitácora, hecha desde la consola (RN-14).
    assert consultar_valor(
        app, "SELECT COUNT(*) FROM bitacora WHERE tabla_afectada = 'salida' AND accion = 'creacion' "
             "AND registro_id > %s AND ip = 'consola'", (ultima_salida_antes,)) == creadas

    assert _programar(app, 10) == 0                                 # la segunda vez no repite


def test_flask_salidas_programar_no_vuelve_a_poner_una_salida_que_el_operador_cancelo(
        app, ultima_salida_antes):
    from app.modelos import salida

    _programar(app, 6)
    cancelada = [s for s in _salidas(app) if s["id"] > ultima_salida_antes][-1]
    with app.app_context():
        salida.cancelar(actor(2), cancelada["id"], "Prueba: el lago amaneció movido")
    _programar(app, 6)
    assert not [s for s in _salidas(app) if s["id"] > cancelada["id"]
                and (s["ruta_id"], s["dia"]) == (cancelada["ruta_id"], cancelada["dia"])]


def test_flask_salidas_programar_sin_operador_activo_avisa_y_no_crea_nada(app, monkeypatch):
    from app.modelos import usuario

    antes = consultar_valor(app, "SELECT COUNT(*) FROM salida")
    monkeypatch.setattr(usuario, "operador_activo", lambda: None)
    resultado = app.test_cli_runner().invoke(args=["salidas", "programar"])
    assert resultado.exit_code != 0
    assert "No hay un operador activo" in resultado.output
    assert app.test_cli_runner().invoke(args=["salidas", "programar", "--dias", "0"]).exit_code == 2
    assert consultar_valor(app, "SELECT COUNT(*) FROM salida") == antes


def test_programar_salidas_es_tarea_del_operador(app):
    from app.modelos import PermisoDenegado, salida

    with app.app_context(), pytest.raises(PermisoDenegado):
        salida.programar_proximas(actor(1))                         # el admin mira, no programa


# --- ZIP de la entrega (F8) ----------------------------------------------------------------------

def _proyecto_de_juguete(raiz):
    """Un proyecto mínimo con todo lo que NO debe ir en el ZIP."""
    for ruta, texto in {
        ".env": "SECRET_KEY=clave-super-secreta-123\nBD_CONTRASENA=otra-clave-456\n",
        ".env.example": "SECRET_KEY=\nBD_CONTRASENA=\n",
        ".env.local": "SECRET_KEY=x\n",
        ".coverage": "datos", "app/a.py": "x = 1\n", "app/__pycache__/a.cpython-311.pyc": "b",
        ".venv/Lib/site.py": "", "logs/app.log": "arranque", ".pytest_cache/v": "",
        "docs/leeme.md": "# hola\n",
    }.items():
        archivo = raiz / ruta
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(texto, encoding="utf-8")


def test_el_zip_no_lleva_env_ni_venv_ni_caches_ni_registros(tmp_path):
    from scripts import empaquetar

    _proyecto_de_juguete(tmp_path)
    nombres = [r.as_posix() for r in empaquetar.archivos(tmp_path)]
    assert nombres == [".env.example", "app/a.py", "docs/leeme.md"]


def test_el_zip_no_se_arma_si_un_archivo_lleva_un_secreto_del_env(tmp_path):
    import pytest

    from scripts import empaquetar

    _proyecto_de_juguete(tmp_path)
    (tmp_path / "docs" / "notas.md").write_text("la clave es otra-clave-456", encoding="utf-8")
    with pytest.raises(SystemExit, match="notas.md"):
        empaquetar.armar(tmp_path / "salida" / "entrega.zip", tmp_path)
    assert not (tmp_path / "salida" / "entrega.zip").exists()


def test_el_proyecto_real_se_puede_empaquetar_sin_secretos(tmp_path):
    import zipfile

    from scripts import empaquetar

    lista = empaquetar.armar(tmp_path / "entrega.zip")
    nombres = zipfile.ZipFile(tmp_path / "entrega.zip").namelist()
    assert len(nombres) == len(lista) > 100
    assert "titicaca_vivo/.env.example" in nombres and "titicaca_vivo/README.md" in nombres
    assert "titicaca_vivo/.env" not in nombres
    assert not [n for n in nombres if "__pycache__" in n or n.endswith((".pyc", ".log"))]
