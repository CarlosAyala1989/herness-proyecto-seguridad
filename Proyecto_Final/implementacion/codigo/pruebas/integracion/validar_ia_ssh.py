"""Aceptación explícita de los VPS guardados con recursos temporales y agentes reales.

Ejecutar manualmente con --ejecutar; no forma parte de la suite automática.
"""

import argparse
import asyncio
import json
import shlex
import time
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from uuid import uuid4

import pytest

from aplicacion.base_datos import crear_fabrica_sesiones, crear_motor_base_datos
from aplicacion.conexiones.transporte_ssh import crear_transporte_ssh
from aplicacion.configuracion import Configuracion
from aplicacion.configuracion_local import guardar_configuracion
from aplicacion.servicios.cliente_sesion_ia import solicitar_sesion
from aplicacion.servicios.gestor_telegram import GestorTelegram
from aplicacion.servicios.ia_local import IALocal
from aplicacion.servicios.instrucciones_ia import (
    construir_instrucciones_sistema,
    preparar_espacio_agente,
)
from aplicacion.servicios.sesion_ia import SesionHerramientasIA

pytestmark = pytest.mark.integracion


async def accion(tarea, identificador, codigo, parametros=None, confirmar=False):
    return await solicitar_sesion(
        tarea.archivo,
        "POST",
        f"/api/v1/servidores/{identificador}/acciones/{codigo}",
        {"parametros": parametros or {}, "confirmar": confirmar},
    )


async def ssh(tarea, identificador, comando, plazo=30):
    resultado = await accion(
        tarea,
        identificador,
        "ejecutar_comando_ssh",
        {"comando": comando, "tiempo_limite_segundos": plazo},
        True,
    )
    return resultado["datos"]


async def validar_backend(tarea, servidor, sufijo, informe):
    identificador, nombre = servidor["id_servidor"], servidor["nombre"]
    usuario = "hv" + sufijo[:12]
    grupo = "hg" + sufijo[:12]
    unidad = "hermes-validacion-" + sufijo + ".service"
    directorio = "/tmp/hermes-validacion-" + sufijo  # noqa: S108 - destino remoto único, mkdir exclusivo y modo 700
    creada_cuenta = False
    try:
        for codigo in (
            "obtener_capacidad",
            "obtener_diagnostico",
            "listar_procesos",
            "consultar_red",
            "listar_servicios_fallidos",
            "consultar_eventos",
        ):
            resultado = await accion(tarea, identificador, codigo)
            if resultado["estado"] != "completada":
                raise RuntimeError(codigo + " falló")
            informe.append({"servidor": nombre, "prueba": codigo, "ok": True})
        preparado = await ssh(
            tarea,
            identificador,
            f"set -e; test ! -e {directorio}; mkdir -m 700 {directorio}; "
            f"printf prueba > {directorio}/original; chmod 600 {directorio}/original; "
            f"cp -p {directorio}/original {directorio}/copia; mv {directorio}/original {directorio}/renombrado; "
            f"cmp {directorio}/copia {directorio}/renombrado; groupadd {grupo}",
        )
        if not preparado["exito"]:
            raise RuntimeError("No se pudo preparar el recurso temporal")
        informe.append(
            {"servidor": nombre, "prueba": "archivos_crear_copiar_renombrar_permisos", "ok": True}
        )
        await accion(
            tarea, identificador, "crear_usuario_sistema", {"nombre_usuario": usuario}, True
        )
        creada_cuenta = True
        await accion(
            tarea,
            identificador,
            "cambiar_grupo_usuario_sistema",
            {"nombre_usuario": usuario, "nombre_grupo": grupo, "operacion_grupo": "agregar"},
            True,
        )
        grupos = await ssh(tarea, identificador, f"id -nG {usuario}")
        if grupo not in grupos["salida"].split():
            raise RuntimeError("La pertenencia al grupo no se confirmó")
        await accion(
            tarea, identificador, "bloquear_usuario_sistema", {"nombre_usuario": usuario}, True
        )
        informe.append(
            {"servidor": nombre, "prueba": "usuario_temporal_crear_grupo_bloquear", "ok": True}
        )
        programa = "[Unit]\nDescription=Validacion temporal de Hermes\n[Service]\nType=simple\nExecStart=/usr/bin/sleep 180\n"
        preparado = await ssh(
            tarea,
            identificador,
            f"set -e; test ! -e /run/systemd/system/{unidad}; printf %s {shlex.quote(programa)} > /run/systemd/system/{unidad}; systemctl daemon-reload",
        )
        if not preparado["exito"]:
            raise RuntimeError("No se pudo preparar el servicio temporal")
        for operacion in (
            "iniciar_servicio",
            "reiniciar_servicio",
            "consultar_servicio",
            "detener_servicio",
        ):
            r = await accion(
                tarea,
                identificador,
                operacion,
                {"nombre_servicio": unidad},
                operacion != "consultar_servicio",
            )
            if (
                operacion in {"iniciar_servicio", "reiniciar_servicio", "consultar_servicio"}
                and r["datos"]["estado"] != "activo"
            ):
                raise RuntimeError("El servicio temporal no está activo")
            if operacion == "detener_servicio" and r["datos"]["estado"] != "inactivo":
                raise RuntimeError("El servicio temporal no quedó detenido")
        informe.append(
            {
                "servidor": nombre,
                "prueba": "servicio_temporal_iniciar_reiniciar_consultar_detener",
                "ok": True,
            }
        )
        fallo = await ssh(tarea, identificador, "printf fallo-de-prueba >&2; exit 7")
        if fallo["codigo_salida"] != 7 or fallo["exito"]:
            raise RuntimeError("Se ocultó una salida remota fallida")
        informe.append({"servidor": nombre, "prueba": "salida_no_cero_conservada", "ok": True})
    finally:
        if creada_cuenta:
            await accion(
                tarea, identificador, "eliminar_usuario_sistema", {"nombre_usuario": usuario}, True
            )
        # Nombres exclusivos de esta ejecución; nunca derivados de la salida del modelo.
        limpieza = await ssh(
            tarea,
            identificador,
            f"systemctl stop {unidad} 2>/dev/null || true; "
            f"rm -f -- /run/systemd/system/{unidad}; systemctl daemon-reload; "
            f"groupdel {grupo} 2>/dev/null || true; rm -rf -- {directorio}; "
            f"test ! -e {directorio} && test ! -e /run/systemd/system/{unidad} && ! id {usuario} >/dev/null 2>&1 && ! getent group {grupo} >/dev/null",
        )
        informe.append(
            {"servidor": nombre, "prueba": "limpieza_backend_verificada", "ok": limpieza["exito"]}
        )


def elegir_modelo(modelos, proveedor):
    preferencias = {
        "codex": ("gpt-6.2-sol", "gpt-6.1-sol"),
        "kiro": ("claude-haiku-5.5", "claude-sonnet-5.5"),
        "antigravity": (),
    }
    modelo = next(
        (
            m
            for identificador in preferencias[proveedor]
            for m in modelos
            if m.identificador == identificador
        ),
        modelos[0],
    )
    esfuerzo = (
        "low" if "low" in modelo.esfuerzos else modelo.esfuerzos[0] if modelo.esfuerzos else ""
    )
    return modelo, esfuerzo


async def validar_agente(gestor, cfg, acceso, proveedor, servidores, sufijo, informe):
    ia = IALocal(cfg.model_copy(update={"tiempo_limite_ia_segundos": 240}))
    directorio = f"/tmp/hermes-validacion-{sufijo}-{proveedor}"  # noqa: S108 - destino remoto exclusivo y modo 700
    contenido = "hermes-prueba-" + sufijo
    try:
        modelo, esfuerzo = elegir_modelo(await ia.listar_modelos(proveedor), proveedor)
        async with SesionHerramientasIA(gestor, cfg, acceso) as tarea:
            with TemporaryDirectory(prefix="hermes-agente-aceptacion-") as temporal:
                reglas = construir_instrucciones_sistema(tarea.archivo)
                await asyncio.to_thread(preparar_espacio_agente, Path(temporal), reglas, proveedor)
                peticion = (
                    "Prueba autorizada de administración remota de VPS-M y VPS-G. "
                    "Usa exclusivamente el cliente de Hermes de tus instrucciones; resuelve los IDs con servidores. "
                    "Obtén capacidad de ambos y, por SSH de Hermes, crea en cada VPS el directorio nuevo "
                    f"{directorio} con modo 700 y el archivo prueba.txt con contenido exacto {contenido}, "
                    "sin salto de línea y con modo 600. Verifica contenido y permisos. "
                    "No cambies nada más, no delegues. Deja esos dos archivos para que el verificador externo "
                    "los compruebe y elimine inmediatamente después de esta respuesta; no los elimines tú aún. "
                    "Devuelve exclusivamente JSON con servidores, cada uno con nombre, cpu_logicas y memoria_total_bytes."
                )
                respuesta = await ia.ejecutar(
                    modelo,
                    esfuerzo,
                    peticion,
                    instrucciones_sistema=reglas,
                    directorio=Path(temporal),
                )
                datos = json.loads(respuesta[respuesta.index("{") : respuesta.rindex("}") + 1])
                valores = {s["nombre"]: s for s in datos["servidores"]}
                if set(valores) != {"VPS-M", "VPS-G"}:
                    raise RuntimeError("El agente no devolvió los dos VPS")
                for servidor in servidores:
                    capacidad = await accion(tarea, servidor["id_servidor"], "obtener_capacidad")
                    observado = valores[servidor["nombre"]]
                    if (
                        observado["cpu_logicas"] != capacidad["datos"]["cpu_logicas"]
                        or observado["memoria_total_bytes"]
                        != capacidad["datos"]["memoria_total_bytes"]
                    ):
                        raise RuntimeError(
                            "Los datos del agente no coinciden con la lectura independiente"
                        )
                    verificacion = await ssh(
                        tarea,
                        servidor["id_servidor"],
                        f'set -e; test "$(cat {directorio}/prueba.txt)" = {shlex.quote(contenido)}; '
                        f'test "$(stat -c %a {directorio}/prueba.txt)" = 600',
                    )
                    if not verificacion["exito"]:
                        raise RuntimeError("La creación remota del agente no se pudo verificar")
                informe.append(
                    {
                        "proveedor": proveedor,
                        "modelo": modelo.identificador,
                        "esfuerzo": esfuerzo,
                        "prueba": "ia_real_lee_crea_archivos_ambos_vps",
                        "ok": True,
                        "metricas": tarea.metricas,
                    }
                )
    except Exception as error:
        informe.append(
            {
                "proveedor": proveedor,
                "prueba": "ia_real_lee_crea_archivos_ambos_vps",
                "ok": False,
                "error": type(error).__name__,
                "detalle": str(error)[:300],
            }
        )
    finally:
        async with SesionHerramientasIA(gestor, cfg, acceso) as limpieza:
            for servidor in servidores:
                r = await ssh(
                    limpieza,
                    servidor["id_servidor"],
                    f"rm -rf -- {directorio}; test ! -e {directorio}",
                )
                informe.append(
                    {
                        "servidor": servidor["nombre"],
                        "proveedor": proveedor,
                        "prueba": "limpieza_agente_verificada",
                        "ok": r["exito"],
                    }
                )


async def ejecutar(argumentos):
    cfg = Configuracion()
    motor = crear_motor_base_datos(cfg)
    gestor = GestorTelegram(
        crear_fabrica_sesiones(motor), lambda s: crear_transporte_ssh(s, cfg), cfg
    )
    acceso = (cfg.id_propietario_telegram, int(time.time()), "validacion-ia-ssh")
    informe = []
    sufijo = uuid4().hex[:12]
    try:
        async with SesionHerramientasIA(gestor, cfg, acceso) as tarea:
            inventario = await solicitar_sesion(tarea.archivo, "GET", "/api/v1/servidores")
            servidores = [s for s in inventario if s["nombre"] in {"VPS-M", "VPS-G"}]
            if len(servidores) != 2:
                raise RuntimeError("Se necesitan los dos VPS registrados y activos")
            for servidor in servidores:
                await validar_backend(tarea, servidor, sufijo, informe)
            informe.append({"prueba": "sesion_backend", "ok": True, "metricas": tarea.metricas})
        for proveedor in argumentos.proveedores:
            await validar_agente(gestor, cfg, acceso, proveedor, servidores, sufijo, informe)
    finally:
        await motor.dispose()
        guardar_configuracion(
            argumentos.informe, json.dumps(informe, ensure_ascii=False, indent=2) + "\n"
        )
    return all(r["ok"] for r in informe)


def principal():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ejecutar", action="store_true", required=True)
    parser.add_argument(
        "--proveedores",
        nargs="*",
        choices=("codex", "antigravity", "kiro"),
        default=["codex", "antigravity", "kiro"],
    )
    parser.add_argument(
        "--informe",
        type=Path,
        default=Path(gettempdir()) / ("hermes-validacion-ia-ssh-" + uuid4().hex + ".json"),
    )
    argumentos = parser.parse_args()
    return 0 if asyncio.run(ejecutar(argumentos)) else 1


if __name__ == "__main__":
    raise SystemExit(principal())
