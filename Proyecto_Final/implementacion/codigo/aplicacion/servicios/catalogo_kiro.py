"""Consulta las capacidades de Kiro por ACP sin enviar instrucciones al modelo."""

import asyncio
import json

from aplicacion.configuracion import Configuracion
from aplicacion.servicios.procesos_ia import entorno_cli, terminar_proceso
from aplicacion.servicios.tipos_ia import ErrorIALocal


async def consultar_catalogo_kiro(configuracion: Configuracion) -> list[dict]:
    """Obtiene las opciones de modelo y esfuerzo anunciadas por la sesión local."""
    proceso = None
    recibidos = 0
    try:
        async with asyncio.timeout(600):
            proceso = await asyncio.create_subprocess_exec(
                configuracion.ejecutable_kiro,
                "acp",
                "--agent-engine",
                "v3",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                cwd=configuracion.directorio_trabajo_ia,
                env=entorno_cli(),
                limit=2_000_001,
                start_new_session=True,
            )

            async def solicitar(numero: int, metodo: str, parametros: dict) -> dict:
                nonlocal recibidos
                solicitud = {"jsonrpc": "2.0", "id": numero, "method": metodo, "params": parametros}
                proceso.stdin.write((json.dumps(solicitud) + "\n").encode("utf-8"))
                await proceso.stdin.drain()
                while linea := await proceso.stdout.readline():
                    recibidos += len(linea)
                    if recibidos > 2_000_000:
                        raise ValueError("catálogo demasiado grande")
                    respuesta = json.loads(linea)
                    if not isinstance(respuesta, dict):
                        raise ValueError("mensaje ACP no válido")
                    if respuesta.get("id") == numero and "method" not in respuesta:
                        if "error" in respuesta or not isinstance(respuesta.get("result"), dict):
                            raise ValueError("solicitud ACP rechazada")
                        return respuesta["result"]
                    if "id" in respuesta and "method" in respuesta:
                        rechazo = {
                            "jsonrpc": "2.0",
                            "id": respuesta["id"],
                            "error": {"code": -32601, "message": "Método no disponible"},
                        }
                        proceso.stdin.write((json.dumps(rechazo) + "\n").encode("utf-8"))
                        await proceso.stdin.drain()
                raise ValueError("Kiro cerró ACP antes de devolver el catálogo")

            await solicitar(
                1,
                "initialize",
                {
                    "protocolVersion": 1,
                    "clientCapabilities": {},
                    "clientInfo": {"name": "hermes", "version": configuracion.version_aplicacion},
                },
            )
            sesion = await solicitar(
                2,
                "session/new",
                {
                    "cwd": str(configuracion.directorio_trabajo_ia.resolve()),
                    "mcpServers": [],
                },
            )
            for opcion in sesion.get("configOptions", []):
                if opcion.get("category") == "model" or opcion.get("id") == "model":
                    modelos = opcion["options"]
                    if isinstance(modelos, list) and modelos:
                        return modelos
            raise ValueError("catálogo de modelos ausente")
    except (OSError, TimeoutError, ValueError, TypeError, KeyError, AttributeError) as error:
        raise ErrorIALocal(
            "No se pudo consultar el catálogo y los esfuerzos de Kiro CLI. Revisa su ruta, autenticación y compatibilidad con ACP V3 desde la terminal."
        ) from error
    finally:
        if proceso is not None:
            await terminar_proceso(proceso)
