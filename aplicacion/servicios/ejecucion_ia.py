"""Ejecución aislada de una tarea de IA y reautorización antes de entregar el resultado."""

import asyncio
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory

from aplicacion.esquemas.acciones import SeleccionServidores
from aplicacion.servicios.gestor_mensajeria import GestorMensajeria
from aplicacion.servicios.ia_local import IALocal
from aplicacion.servicios.instrucciones_ia import (
    construir_instrucciones_sistema,
    preparar_espacio_agente,
)
from aplicacion.servicios.sesion_ia import SesionHerramientasIA
from aplicacion.servicios.tipos_ia import ErrorIALocal, ModeloIA


async def ejecutar_tarea_ia(
    gestor: GestorMensajeria,
    ia: IALocal,
    acceso: tuple[str | int, str | int, str],
    modelo: ModeloIA,
    esfuerzo: str,
    instruccion: str,
    seleccion: SeleccionServidores | None,
) -> str:
    estado = "completada"
    try:
        try:
            async with SesionHerramientasIA(
                gestor, ia.configuracion, acceso, seleccion
            ) as herramientas:
                with TemporaryDirectory(prefix="hermes-agente-") as temporal:
                    directorio = Path(temporal)
                    instrucciones = construir_instrucciones_sistema(herramientas.archivo, seleccion)
                    await asyncio.to_thread(
                        preparar_espacio_agente, directorio, instrucciones, modelo.proveedor
                    )
                    respuesta = await ia.ejecutar(
                        modelo,
                        esfuerzo,
                        instruccion,
                        instrucciones_sistema=instrucciones,
                        directorio=directorio,
                    )
        except ErrorIALocal as error:
            estado = "error"
            respuesta = str(error)
        except Exception:
            estado = "error"
            respuesta = "No se pudo completar la tarea de IA. Revisa la configuración del servicio."
        # Si se revocó el vínculo o el rol durante la tarea, no entrega la respuesta.
        await gestor.registrar_ia(
            acceso[0],
            acceso[1],
            estado,
            modelo.identificador,
            esfuerzo,
            proveedor=modelo.proveedor,
        )
        return respuesta
    except asyncio.CancelledError:
        with suppress(Exception):
            await gestor.registrar_ia(
                acceso[0],
                acceso[1],
                "interrumpida",
                modelo.identificador,
                esfuerzo,
                proveedor=modelo.proveedor,
            )
        raise
