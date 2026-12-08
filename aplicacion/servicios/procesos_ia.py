"""Entorno y terminación de los procesos locales de IA."""

import asyncio
import os
import signal


def entorno_cli() -> dict[str, str]:
    # La autenticación sigue en CODEX_HOME; el hijo no necesita tokens de Hermes
    # ni identificadores internos de la conversación que arrancó el servicio.
    return {
        clave: valor
        for clave, valor in os.environ.items()
        if not clave.startswith("HERMES_")
        and (not clave.startswith("CODEX_") or clave == "CODEX_HOME")
    }


async def terminar_proceso(proceso: asyncio.subprocess.Process) -> None:
    try:
        os.killpg(proceso.pid, signal.SIGTERM)
    except ProcessLookupError:
        await proceso.wait()
        return
    try:
        await asyncio.wait_for(proceso.wait(), timeout=5)
    except TimeoutError:
        pass
    finally:
        # Un hijo puede ignorar SIGTERM aunque el proceso principal ya haya salido.
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await proceso.wait()
