"""Herramienta de terminal y agentes: catálogo con esquemas y ejecución JSON."""

import argparse
import asyncio
import getpass
import json
from pathlib import Path

from pydantic import ValidationError

from aplicacion.acciones.registro import (
    ParametrosComandoSSH,
    listar_definiciones_acciones,
    obtener_definicion_accion,
)
from aplicacion.configuracion_local import guardar_configuracion
from aplicacion.errores import ErrorHermes
from aplicacion.servicios.cliente_api import (
    ConfiguracionCliente,
    ErrorClienteHermes,
    cargar_cliente,
    solicitar_api,
)
from aplicacion.servicios.cliente_sesion_ia import solicitar_sesion


class AnalizadorHermes(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ErrorClienteHermes(
            "argumentos_no_validos",
            "Consulta --help y los esquemas de catalogo para corregir los argumentos.",
        )


def crear_analizador() -> argparse.ArgumentParser:
    analizador = AnalizadorHermes(description=__doc__)
    analizador.add_argument("--configuracion", type=Path, default=Path(".secretos/cliente_ia.json"))
    analizador.add_argument(
        "--sesion", type=Path, help="Capacidad privada de una tarea de IA en ejecución."
    )
    subcomandos = analizador.add_subparsers(dest="comando", required=True)
    subcomandos.add_parser(
        "configurar-cliente",
        help="Guardar credenciales de un usuario existente de Hermes (interactivo).",
    )
    subcomandos.add_parser(
        "catalogo", help="Catálogo local y esquemas JSON; no requiere conexión ni credenciales."
    )
    subcomandos.add_parser(
        "acciones", help="Catálogo filtrado por los permisos del usuario autenticado."
    )
    subcomandos.add_parser("esquema-api", help="OpenAPI de todas las operaciones de Hermes.")
    for nombre in ("servidores", "alertas", "monitoreo"):
        sub = subcomandos.add_parser(nombre)
        sub.add_argument("--limite", type=int, choices=range(1, 101), default=50, metavar="1..100")
        sub.add_argument("--desplazamiento", type=int, default=0)
    subcomandos.add_parser("estado-ia", help="Destino orientativo y métricas de la tarea actual.")
    ssh = subcomandos.add_parser(
        "ssh", help="Administración avanzada mediante el SSH guardado en Hermes."
    )
    destinos = ssh.add_mutually_exclusive_group(required=True)
    destinos.add_argument("--servidor", type=int)
    destinos.add_argument("--servidores", type=int, nargs="+")
    destinos.add_argument("--grupo", type=int)
    destinos.add_argument("--todos", action="store_true")
    entrada = ssh.add_mutually_exclusive_group(required=True)
    entrada.add_argument("--comando", dest="script")
    entrada.add_argument("--archivo", type=Path)
    ssh.add_argument("--tiempo-limite", type=int, default=30)
    ssh.add_argument("--limite-salida", type=int, default=32_768)
    ssh.add_argument("--confirmar", action="store_true")
    accion = subcomandos.add_parser("accion")
    accion.add_argument("codigo")
    seleccion = accion.add_mutually_exclusive_group(required=True)
    seleccion.add_argument("--servidor", type=int)
    seleccion.add_argument("--servidores", type=int, nargs="+")
    seleccion.add_argument("--grupo", type=int)
    seleccion.add_argument("--todos", action="store_true")
    accion.add_argument(
        "--parametros", default="{}", help="Objeto JSON con los parámetros del catálogo."
    )
    accion.add_argument("--confirmar", action="store_true")
    solicitud = subcomandos.add_parser(
        "solicitar", help="Acceder a inventario, archivos, tareas, alertas y demás rutas de la API."
    )
    solicitud.add_argument("metodo", choices=("GET", "POST", "PUT", "PATCH", "DELETE"))
    solicitud.add_argument("ruta")
    solicitud.add_argument("--datos", help="Cuerpo JSON según esquema-api.")
    solicitud.add_argument(
        "--confirmar",
        action="store_true",
        help="Autorizar explícitamente una solicitud que modifica estado.",
    )
    return analizador


def catalogo_local() -> list[dict[str, object]]:
    return [
        {
            "codigo": d.codigo.value,
            "descripcion": d.descripcion,
            "permiso": d.codigo_permiso,
            "requiere_confirmacion": d.requiere_confirmacion,
            "esquema_parametros": d.modelo_parametros.model_json_schema(),
        }
        for d in listar_definiciones_acciones()
    ]


def preparar_peticion(argumentos: argparse.Namespace) -> tuple[str, str, object]:
    comando = argumentos.comando
    if comando == "ssh":
        # El nombre del subcomando ocupa `comando`; el script usa un destino distinto.
        texto = argumentos.script
        if argumentos.archivo is not None:
            with argumentos.archivo.open(encoding="utf-8") as archivo:
                texto = archivo.read(16_001)
        parametros = ParametrosComandoSSH(
            comando=texto,
            tiempo_limite_segundos=argumentos.tiempo_limite,
            limite_salida_bytes=argumentos.limite_salida,
        )
        argumentos.codigo = "ejecutar_comando_ssh"
        argumentos.parametros = parametros.model_dump_json()
        comando = "accion"
    if comando == "accion":
        definicion = obtener_definicion_accion(argumentos.codigo)
        parametros = definicion.validar_parametros(json.loads(argumentos.parametros)).model_dump()
        if definicion.requiere_confirmacion and not argumentos.confirmar:
            raise ErrorClienteHermes("confirmacion_requerida", "La acción requiere --confirmar.")
        cuerpo = {"parametros": parametros, "confirmar": argumentos.confirmar}
        if argumentos.servidor is not None:
            if argumentos.servidor < 1:
                raise ValueError("servidor inválido")
            return (
                "POST",
                f"/api/v1/servidores/{argumentos.servidor}/acciones/{definicion.codigo.value}",
                cuerpo,
            )
        from aplicacion.esquemas.acciones import SeleccionServidores

        seleccion = SeleccionServidores(
            ids_servidores=argumentos.servidores, id_grupo=argumentos.grupo, todos=argumentos.todos
        )
        cuerpo["seleccion"] = seleccion.model_dump(exclude_none=True)
        return "POST", f"/api/v1/acciones-multiples/{definicion.codigo.value}", cuerpo
    if comando == "solicitar":
        if argumentos.metodo != "GET" and not argumentos.confirmar:
            raise ErrorClienteHermes(
                "confirmacion_requerida", "La solicitud que modifica estado requiere --confirmar."
            )
        return (
            argumentos.metodo,
            argumentos.ruta,
            json.loads(argumentos.datos) if argumentos.datos else None,
        )
    rutas = {
        "estado-ia": "/api/v1/ia/estado",
        "acciones": "/api/v1/acciones",
        "esquema-api": "/esquema_api.json",
        "servidores": "/api/v1/servidores",
        "alertas": "/api/v1/alertas",
        "monitoreo": "/api/v1/monitoreo/configuraciones",
    }
    ruta = rutas[comando]
    if hasattr(argumentos, "limite"):
        if argumentos.desplazamiento < 0:
            raise ValueError("desplazamiento negativo")
        ruta += f"?limite={argumentos.limite}&desplazamiento={argumentos.desplazamiento}"
    return "GET", ruta, None


def configurar_cliente(ruta: Path) -> dict[str, bool]:
    configuracion = ConfiguracionCliente(
        url=input("URL API [http://127.0.0.1:8000]: ").strip() or "http://127.0.0.1:8000",
        usuario=input("Usuario de Hermes: ").strip(),
        contrasena=getpass.getpass("Contraseña de Hermes: "),
    )
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    contenido = configuracion.model_dump(mode="json")
    contenido["contrasena"] = configuracion.contrasena.get_secret_value()
    guardar_configuracion(ruta, json.dumps(contenido) + "\n")
    return {"configuracion_guardada": True}


async def ejecutar(argumentos: argparse.Namespace) -> object:
    if argumentos.comando == "catalogo":
        return catalogo_local()
    if argumentos.comando == "configurar-cliente":
        return await asyncio.to_thread(configurar_cliente, argumentos.configuracion)
    metodo, ruta, cuerpo = preparar_peticion(argumentos)
    if argumentos.sesion is not None:
        return await solicitar_sesion(argumentos.sesion, metodo, ruta, cuerpo)
    return await solicitar_api(cargar_cliente(argumentos.configuracion), metodo, ruta, cuerpo)


def resultado_correcto(datos: object) -> bool:
    if not isinstance(datos, dict):
        return True
    if (
        datos.get("estado") in {"error", "fallida", "completada_con_errores"}
        or datos.get("exito") is False
    ):
        return False
    contenido = datos.get("datos")
    if isinstance(contenido, dict) and contenido.get("exito") is False:
        return False
    resultados = datos.get("resultados", [])
    return not isinstance(resultados, list) or all(resultado_correcto(r) for r in resultados)


def principal() -> int:
    try:
        argumentos = crear_analizador().parse_args()
        datos = asyncio.run(ejecutar(argumentos))
        correcto = resultado_correcto(datos)
        respuesta = {"ok": correcto, "datos": datos}
        if not correcto:
            respuesta.update(
                codigo="operacion_fallida",
                mensaje="Una o más operaciones fallaron; consulta los resultados y códigos de salida.",
            )
        print(json.dumps(respuesta, ensure_ascii=False, allow_nan=False))
        return 0 if correcto else 1
    except (ErrorClienteHermes, ErrorHermes) as error:
        print(
            json.dumps(
                {"ok": False, "codigo": error.codigo, "mensaje": str(error)}, ensure_ascii=False
            )
        )
    except (ValueError, ValidationError, TypeError, OSError):
        print(
            json.dumps(
                {
                    "ok": False,
                    "codigo": "entrada_no_valida",
                    "mensaje": "Revisa los argumentos y los esquemas del catálogo.",
                }
            )
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(principal())
