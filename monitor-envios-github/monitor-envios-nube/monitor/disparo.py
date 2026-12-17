"""Mantiene docs/disparo.json sellado con la CLAVE_PANEL vigente.

Ese fichero es el permiso del panel para lanzar comprobaciones: el token de
GitHub, cifrado con la misma contraseña que los datos. Lo escribía una
herramienta a mano (herramientas/cifrar_secreto.py) y nadie lo volvía a tocar,
así que al cambiar CLAVE_PANEL se quedaba cerrado con la vieja: el panel
entraba con la nueva, pero «Actualizar» ya no podía lanzar nada y lo callaba.

Cada jornada lo revisa:

- Con el Secret TOKEN_PANEL puesto, el fichero se sella con ese token y la
  CLAVE_PANEL vigente siempre que haga falta: si no abre con la clave actual
  o si guarda otro token. Es la forma que no se rompe nunca.
- Sin él, si abre con la contraseña anterior (CLAVE_PANEL_ANTERIOR) se vuelve
  a sellar con la actual; si no abre con ninguna, se avisa en el log y se
  deja como está: sin el token en claro no hay nada que sellar.

    python -m monitor.disparo
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from monitor import config
from monitor.cifrado import cifrar, descifrar

log = logging.getLogger(__name__)
FICHERO = Path(__file__).resolve().parent.parent / "docs" / "disparo.json"


def _abre(sobre: dict, clave: str):
    try:
        return descifrar(sobre, clave)
    except Exception:  # noqa: BLE001
        return None


def _sellar(ruta: Path, contenido: dict, clave: str) -> None:
    nuevo = cifrar(contenido, clave)
    assert _abre(nuevo, clave) == contenido, "el sobre nuevo no se abre con la clave"
    ruta.write_text(json.dumps(nuevo, ensure_ascii=False, indent=1), encoding="utf-8")


def resellar(ruta: Path = FICHERO, clave: str | None = None, anterior: str | None = None,
             token: str | None = None) -> str:
    """Devuelve qué ha hecho: «al día», «resellado», «creado», «sin fichero»,
    «sin clave» o «ilegible»."""
    clave = config.CLAVE_PANEL if clave is None else clave
    anterior = config.CLAVE_PANEL_ANTERIOR if anterior is None else anterior
    token = config.TOKEN_PANEL if token is None else token
    if not clave:
        return "sin clave"
    if not ruta.exists():
        if token:
            _sellar(ruta, {"token": token}, clave)
            return "creado"
        return "sin fichero"
    sobre = json.loads(ruta.read_text(encoding="utf-8"))
    actual = _abre(sobre, clave)
    if token:
        if actual == {"token": token}:
            return "al día"
        _sellar(ruta, {"token": token}, clave)
        return "resellado"
    if actual is not None:
        return "al día"
    contenido = _abre(sobre, anterior) if anterior else None
    if contenido is None:
        return "ilegible"
    _sellar(ruta, contenido, clave)
    return "resellado"


def main() -> int:
    hecho = resellar()
    mensajes = {
        "al día":      "docs/disparo.json ya está sellado con la CLAVE_PANEL actual.",
        "resellado":   "docs/disparo.json resellado con la CLAVE_PANEL vigente.",
        "creado":      "docs/disparo.json creado con TOKEN_PANEL y la CLAVE_PANEL vigente.",
        "sin fichero": "No hay docs/disparo.json: el panel no podrá lanzar comprobaciones.",
        "sin clave":   "Sin CLAVE_PANEL no se puede revisar docs/disparo.json.",
        "ilegible":    "docs/disparo.json no abre con la CLAVE_PANEL actual ni con CLAVE_PANEL_ANTERIOR: "
                       "el botón «Actualizar» del panel no podrá lanzar comprobaciones hasta resellarlo "
                       "(crea el Secret TOKEN_PANEL con el token de GitHub y se sellará solo).",
    }
    print(("::warning::" if hecho == "ilegible" else "") + mensajes[hecho])
    return 0


if __name__ == "__main__":
    sys.exit(main())
