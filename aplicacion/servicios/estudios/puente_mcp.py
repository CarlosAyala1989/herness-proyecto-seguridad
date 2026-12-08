"""MCP stdio: registra acciones de Hermes, sin ejecutar comandos ni acceder a SSH."""

import json
import os
import sys
from pathlib import Path

from aplicacion.servicios.estudios.agente import HERRAMIENTAS


def procesar(solicitud: dict, registro: Path) -> dict | None:
    if "id" not in solicitud:
        return None
    metodo = solicitud.get("method")
    parametros = solicitud.get("params") or {}
    resultado = {}
    if metodo == "initialize":
        resultado = {
            "protocolVersion": parametros.get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "hermes-estudios", "version": "2"},
        }
    elif metodo == "tools/list":
        resultado = {
            "tools": [
                {
                    "name": h["function"]["name"],
                    "description": h["function"]["description"]
                    + " Registra una acción para el controlador. Concluye después de registrarla; "
                    "el resultado real llegará en el siguiente paso de Hermes.",
                    "inputSchema": h["function"]["parameters"],
                }
                for h in HERRAMIENTAS
            ]
        }
    elif metodo == "tools/call":
        nombre = parametros.get("name")
        argumentos = parametros.get("arguments")
        if nombre not in {h["function"]["name"] for h in HERRAMIENTAS} or not isinstance(
            argumentos, dict
        ):
            return {
                "jsonrpc": "2.0",
                "id": solicitud["id"],
                "error": {"code": -32602, "message": "Acción de Hermes no válida."},
            }
        descriptor = os.open(registro, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(descriptor, "w") as archivo:
            archivo.write(json.dumps({"nombre": nombre, "argumentos": argumentos}) + "\n")
            archivo.flush()
            os.fsync(archivo.fileno())
        resultado = {
            "content": [
                {
                    "type": "text",
                    "text": "Acción registrada. Concluye el turno sin invocar más herramientas. "
                    "Hermes ejecutará la acción y entregará el resultado real en el siguiente paso.",
                }
            ],
            "isError": False,
        }
    elif metodo not in {"ping", "logging/setLevel"}:
        return {
            "jsonrpc": "2.0",
            "id": solicitud["id"],
            "error": {"code": -32601, "message": "Método MCP no disponible."},
        }
    return {"jsonrpc": "2.0", "id": solicitud["id"], "result": resultado}


def principal() -> None:
    registro = Path(sys.argv[1])
    for linea in sys.stdin:
        try:
            solicitud = json.loads(linea)
            respuesta = procesar(solicitud, registro)
        except (ValueError, TypeError, KeyError):
            respuesta = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700}}
        if respuesta is not None:
            print(json.dumps(respuesta), flush=True)


if __name__ == "__main__":
    principal()
