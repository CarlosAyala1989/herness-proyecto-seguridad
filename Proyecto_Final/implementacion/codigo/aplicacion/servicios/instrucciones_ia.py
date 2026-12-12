"""Construcción del prompt común sin incluir credenciales ni información de claves."""

import json
import shlex
import sys
from importlib.resources import files
from pathlib import Path

from aplicacion.esquemas.acciones import SeleccionServidores


def construir_instrucciones_sistema(
    archivo_sesion: Path, seleccion: SeleccionServidores | None = None
) -> str:
    invocacion = shlex.join(
        [sys.executable, "-m", "aplicacion.comandos.hermes", "--sesion", str(archivo_sesion)]
    )
    contexto = (
        "Selección orientativa del chat (no sustituye un destino explícito): "
        + json.dumps(seleccion.model_dump(exclude_none=True))
        if seleccion
        else "No hay una selección previa. Resuelve el servidor por su nombre en el inventario."
    )
    plantilla = files("aplicacion.recursos").joinpath("sistema_ia.md").read_text(encoding="utf-8")
    return plantilla.replace("{{COMANDO_HERMES}}", invocacion).replace(
        "{{CONTEXTO_SELECCION}}", contexto
    )


def preparar_espacio_agente(
    directorio: Path, instrucciones: str, proveedor: str | None = None
) -> None:
    """Reglas nativas siempre activas de Antigravity y prompt de agente de Kiro."""
    if proveedor in {None, "antigravity"}:
        (directorio / "AGENTS.md").write_text(instrucciones, encoding="utf-8")
    if proveedor not in {None, "kiro"}:
        return
    agentes = directorio / ".kiro" / "agents"
    agentes.mkdir(parents=True, mode=0o700)
    (agentes / "hermes-operador.json").write_text(
        json.dumps(
            {
                "name": "hermes-operador",
                "description": "Operador de servidores registrados de Hermes por SSH",
                "prompt": instrucciones,
                "tools": ["shell", "read", "write"],
                "includeMcpJson": False,
                "includePowers": False,
                "permissions": {
                    "rules": [
                        {"capability": "shell", "effect": "allow"},
                        {"capability": "fs_read", "effect": "allow"},
                        {"capability": "fs_write", "effect": "allow"},
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
