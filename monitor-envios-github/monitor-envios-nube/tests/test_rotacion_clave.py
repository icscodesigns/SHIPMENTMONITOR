"""Cambiar CLAVE_PANEL no puede dejar el monitor ni el panel encerrados fuera.

Antes, al cambiar el Secret, cada comprobación fallaba al abrir su propio
historial, datos.json nunca se reescribía con la clave nueva y el panel no
abría con ella: un callejón sin salida. Y docs/disparo.json —el permiso del
panel para lanzar comprobaciones— se quedaba para siempre con la vieja.
"""
from __future__ import annotations

import importlib
import json

import pytest

from monitor import config as config_modulo
from monitor.cifrado import cifrar, descifrar


@pytest.fixture(autouse=True)
def _restaurar():
    yield
    importlib.reload(config_modulo)


def con_claves(monkeypatch, nueva, anterior=None):
    monkeypatch.setenv("CLAVE_PANEL", nueva)
    if anterior is None:
        monkeypatch.delenv("CLAVE_PANEL_ANTERIOR", raising=False)
    else:
        monkeypatch.setenv("CLAVE_PANEL_ANTERIOR", anterior)
    importlib.reload(config_modulo)
    import monitor.estado as estado
    import monitor.disparo as disparo
    return importlib.reload(estado), importlib.reload(disparo)


HISTORIAL = {"version": 1, "envios": {"E1": {"campos": {}}}, "eventos": [{"id": 7}], "ejecuciones": [], "meta": {}}


def test_con_la_anterior_se_conserva_el_historial_y_se_resella(monkeypatch, tmp_path):
    fichero = tmp_path / "datos.json"
    fichero.write_text(json.dumps(cifrar(HISTORIAL, "vieja")), encoding="utf-8")
    estado, _ = con_claves(monkeypatch, "nueva", anterior="vieja")

    recuperado = estado.cargar(ruta=fichero)
    assert recuperado["eventos"] == [{"id": 7}]
    estado.guardar(recuperado, ruta=fichero)
    sobre = json.loads(fichero.read_text(encoding="utf-8"))
    assert descifrar(sobre, "nueva")["envios"] == {"E1": {"campos": {}}}   # ya abre con la nueva


def test_sin_la_anterior_no_se_bloquea_empieza_de_cero_y_aparta_el_fichero(monkeypatch, tmp_path):
    fichero = tmp_path / "datos.json"
    fichero.write_text(json.dumps(cifrar(HISTORIAL, "vieja")), encoding="utf-8")
    estado, _ = con_claves(monkeypatch, "nueva")

    with pytest.raises(estado.ClaveCambiada):
        estado.cargar(ruta=fichero)
    limpio = estado.empezar_tras_cambio_de_clave(ruta=fichero)
    assert limpio["envios"] == {} and limpio["eventos"] == []
    apartado = json.loads((tmp_path / "datos.anterior.json").read_text(encoding="utf-8"))
    assert descifrar(apartado, "vieja")["eventos"] == [{"id": 7}]          # recuperable con la vieja


def test_el_primer_arranque_tras_el_cambio_no_avisa_de_todo_como_nuevo(monkeypatch, tmp_path):
    estado, _ = con_claves(monkeypatch, "nueva")
    limpio = estado.empezar_tras_cambio_de_clave(ruta=tmp_path / "no-existe.json")
    nuevos = estado.sincronizar(limpio, [{"id": "E1", "campos": {"estado": "TRANSITO"}, "hash": "x"}])
    assert nuevos == []


def test_el_permiso_del_panel_se_resella_con_la_nueva(monkeypatch, tmp_path):
    fichero = tmp_path / "disparo.json"
    fichero.write_text(json.dumps(cifrar({"token": "tok"}, "vieja")), encoding="utf-8")
    _, disparo = con_claves(monkeypatch, "nueva", anterior="vieja")

    assert disparo.resellar(ruta=fichero) == "resellado"
    assert descifrar(json.loads(fichero.read_text(encoding="utf-8")), "nueva") == {"token": "tok"}
    assert disparo.resellar(ruta=fichero) == "al día"                       # y la segunda vez no toca nada


def test_sin_la_anterior_el_permiso_se_deja_y_se_avisa(monkeypatch, tmp_path):
    fichero = tmp_path / "disparo.json"
    original = json.dumps(cifrar({"token": "tok"}, "vieja"))
    fichero.write_text(original, encoding="utf-8")
    _, disparo = con_claves(monkeypatch, "nueva")

    assert disparo.resellar(ruta=fichero) == "ilegible"
    assert fichero.read_text(encoding="utf-8") == original


def test_con_token_panel_se_sella_aunque_no_abra_con_ninguna(monkeypatch, tmp_path):
    """El caso real: se cambió la contraseña sin CLAVE_PANEL_ANTERIOR."""
    fichero = tmp_path / "disparo.json"
    fichero.write_text(json.dumps(cifrar({"token": "viejo"}, "vieja")), encoding="utf-8")
    _, disparo = con_claves(monkeypatch, "nueva")
    assert disparo.resellar(ruta=fichero, token="tok-nuevo") == "resellado"
    assert descifrar(json.loads(fichero.read_text(encoding="utf-8")), "nueva") == {"token": "tok-nuevo"}
    assert disparo.resellar(ruta=fichero, token="tok-nuevo") == "al día"


def test_con_token_panel_se_crea_si_falta(monkeypatch, tmp_path):
    fichero = tmp_path / "disparo.json"
    _, disparo = con_claves(monkeypatch, "nueva")
    assert disparo.resellar(ruta=fichero, token="tok") == "creado"
    assert descifrar(json.loads(fichero.read_text(encoding="utf-8")), "nueva") == {"token": "tok"}
