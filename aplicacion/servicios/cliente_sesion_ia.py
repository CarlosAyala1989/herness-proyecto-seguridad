"""Cliente de la capacidad Unix efímera de una tarea de IA."""

import asyncio
import json
import os
import re
import stat
from contextlib import suppress
from pathlib import Path

from aplicacion.servicios.cliente_api import ErrorClienteHermes, validar_ruta_api


def cargar_sesion(ruta: Path) -> dict[str, str]:
    try:
        descriptor = os.open(ruta, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as archivo:
            info = os.fstat(archivo.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                raise ValueError("archivo no privado")
            datos = json.loads(archivo.read(16_385))
        if not re.fullmatch(r"[a-f0-9]{64}", datos["token"]):
            raise ValueError("capacidad no válida")
        socket = Path(datos["socket"])
        if not socket.is_absolute() or socket.parent != ruta.resolve().parent:
            raise ValueError("socket ajeno a la sesión")
        return datos
    except (OSError, ValueError, TypeError, KeyError):
        raise ErrorClienteHermes(
            "sesion_ia_no_valida", "La sesión de herramientas no existe, caducó o no es privada."
        ) from None


async def solicitar_sesion(ruta: Path, metodo: str, destino: str, datos: object = None) -> object:
    validar_ruta_api(destino)
    configuracion = cargar_sesion(ruta)
    escritor = None
    try:
        async with asyncio.timeout(315):
            lector, escritor = await asyncio.open_unix_connection(
                configuracion["socket"], limit=4_000_001
            )
            contenido = json.dumps(
                {"token": configuracion["token"], "metodo": metodo, "ruta": destino, "datos": datos}
            ).encode("utf-8")
            if len(contenido) > 131_071:
                raise ValueError("solicitud demasiado grande")
            escritor.write(contenido + b"\n")
            await escritor.drain()
            respuesta = json.loads(await lector.readline())
            if not respuesta.get("ok"):
                raise ErrorClienteHermes(
                    respuesta.get("codigo", "error_herramienta"),
                    respuesta.get("mensaje", "La herramienta falló."),
                )
            return respuesta["datos"]
    except (OSError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
        raise ErrorClienteHermes(
            "sesion_ia_no_disponible", "La sesión de herramientas terminó o no responde."
        ) from None
    finally:
        if escritor is not None:
            escritor.close()
            with suppress(ConnectionError, OSError):
                await escritor.wait_closed()
