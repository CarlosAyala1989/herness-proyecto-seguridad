"""Comprobaciones de transporte, acciones y medición sin activar incidentes."""

import asyncio
from pathlib import Path

import aiohttp

from aplicacion.esquemas.estudios import ConfiguracionEstudio
from aplicacion.servicios.estudios.agente import HERRAMIENTAS
from aplicacion.servicios.estudios.archivos import guardar_json
from aplicacion.servicios.estudios.modelos import ClienteModelo, ErrorProveedor, _motivo_cli


async def diagnosticar_modelos(config: ConfiguracionEstudio, directorio: Path) -> dict:
    from aplicacion.servicios.estudios.ejecucion import huella_fuentes

    filas = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None)) as sesion:
        for modelo in config.modelos:
            fila = {"modelo": modelo.alias, "seleccion": modelo.model_dump(mode="json")}
            cliente = ClienteModelo(modelo, sesion, config.presupuesto.espera_inactividad_segundos)
            try:
                respuesta = await cliente.responder(
                    [
                        {"role": "system", "content": "Eres el operador de Hermes."},
                        {
                            "role": "user",
                            "content": (
                                "Comprobación de conexión, sin servidor ni incidente activo. "
                                "No uses herramientas nativas. Devuelve una acción finalizar con "
                                "exito=true, diagnostico=conexion comprobada y evidencias=[ACP/CLI]. "
                                "No consultes archivos ni ejecutes comandos."
                            ),
                        },
                    ],
                    HERRAMIENTAS,
                    None,
                    config.temperatura,
                )
                llamadas = respuesta.mensaje.get("tool_calls") or []
                accion_valida = len(llamadas) == 1 and (
                    llamadas[0].get("function", {}).get("name") == "finalizar"
                )
                uso = respuesta.uso
                medido = uso.total is not None or uso.uso_proveedor is not None
                fila.update(
                    estado="correcto" if accion_valida and medido else "incompleto",
                    accion_valida=accion_valida,
                    medicion_disponible=medido,
                    uso=uso.model_dump(),
                    segundos=respuesta.segundos,
                    modelo_informado=respuesta.modelo_informado,
                )
            except (ErrorProveedor, TimeoutError, OSError) as error:
                fila.update(
                    estado="error",
                    categoria=getattr(error, "categoria", _motivo_cli(str(error).encode(), b"")),
                    tipo_error=type(error).__name__,
                )
                if isinstance(error, ErrorProveedor) and hasattr(error, "codigo"):
                    fila["codigo_acp"] = error.codigo
                    fila["metodo_acp"] = error.metodo
            filas.append(fila)
            guardar_json(directorio / "diagnostico_modelos.json", {"modelos": filas})
            print({"diagnostico": modelo.alias, "estado": fila["estado"]}, flush=True)
            # Ceder al operador entre proveedores, sin imponer duración total.
            await asyncio.sleep(0)
    informe = {
        "modelos": filas,
        "listo": all(f["estado"] == "correcto" for f in filas),
        "huella_fuentes": huella_fuentes(),
    }
    guardar_json(directorio / "diagnostico_modelos.json", informe)
    return informe
