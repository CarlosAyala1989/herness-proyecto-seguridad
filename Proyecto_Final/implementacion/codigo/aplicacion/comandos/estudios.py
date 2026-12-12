"""CLI de investigación, reservado al operador local con acceso al inventario SSH."""

import argparse
import asyncio
import json
import os
import secrets
import shlex
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import aiohttp
from sqlalchemy import select

from aplicacion.base_datos import crear_fabrica_sesiones, crear_motor_base_datos
from aplicacion.conexiones.transporte_ssh import crear_transporte_ssh
from aplicacion.configuracion import Configuracion
from aplicacion.esquemas.estudios import ConfiguracionEstudio, EnsayoPlanificado
from aplicacion.modelos.enumeraciones import SistemaOperativo
from aplicacion.modelos.servidor import Servidor
from aplicacion.servicios.estudios.agente import HERRAMIENTAS, PROMPT, huella_agente
from aplicacion.servicios.estudios.archivos import guardar_json
from aplicacion.servicios.estudios.catalogo import huella_catalogo, listar_casos
from aplicacion.servicios.estudios.ejecucion import (
    POLITICA_SUPERVISION,
    ejecutar_ensayo,
    huella_fuentes,
)
from aplicacion.servicios.estudios.informes import cargar_resultados, exportar
from aplicacion.servicios.estudios.laboratorio import (
    LaboratorioDocker,
    construir_imagen,
    huella_receta,
)
from aplicacion.servicios.estudios.modelos import ClienteModelo
from aplicacion.servicios.estudios.planificacion import (
    huella_configuracion,
    planificar,
    resolver_caso,
    seleccionar_pendientes,
)
from aplicacion.servicios.estudios.preparacion import validar_laboratorio


def crear_analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(description=__doc__)
    sub = analizador.add_subparsers(dest="comando", required=True)
    sub.add_parser("catalogo", help="Listar los 32 casos y sus causas (solo investigador).")
    sub.add_parser("esquema", help="Exportar el esquema JSON de configuración.")
    for nombre in (
        "planificar",
        "preflight",
        "construir",
        "preparar-casos",
        "diagnosticar-modelos",
        "validar-laboratorio",
        "ejecutar",
        "ejecutar-caso",
        "siguiente",
        "estado",
    ):
        comando = sub.add_parser(nombre)
        comando.add_argument("configuracion", type=Path)
        if nombre in {"ejecutar-caso", "siguiente", "estado"}:
            comando.add_argument(
                "--caso", required=nombre != "estado", help="Número (1–32) o ID, como WEB-01."
            )
        if nombre == "ejecutar-caso":
            comando.add_argument(
                "--permitir-diagnostico-parcial",
                action="store_true",
                help=(
                    "Ejecutar perfiles aunque el diagnóstico vigente identifique fallos; "
                    "cada fallo se conserva en sus resultados."
                ),
            )
        if nombre in {
            "construir",
            "preparar-casos",
            "diagnosticar-modelos",
            "validar-laboratorio",
            "ejecutar",
            "ejecutar-caso",
            "siguiente",
        }:
            comando.add_argument(
                "--confirmar",
                action="store_true",
                required=True,
                help="Autorizar construcción o ensayos pagados del plan exacto.",
            )
    informe = sub.add_parser("resumir")
    informe.add_argument("directorio", type=Path)
    anotacion = sub.add_parser("anotar-diagnostico")
    anotacion.add_argument("directorio", type=Path)
    anotacion.add_argument("ensayo")
    anotacion.add_argument("--correcto", choices=("si", "no"), required=True)
    anotacion.add_argument("--revisor", required=True)
    anotacion.add_argument("--justificacion", required=True)
    return analizador


def preparar_plan(config: ConfiguracionEstudio) -> tuple[Path, dict]:
    ensayos = planificar(config)
    directorio = config.directorio_resultados / config.nombre
    manifiesto = {
        "version": "1",
        "huella_configuracion": huella_configuracion(config),
        "huella_agente": huella_agente(),
        "huella_catalogo": huella_catalogo(),
        "huella_fuentes": huella_fuentes(),
        "configuracion": config.model_dump(mode="json"),
        "total_ensayos": len(ensayos),
        "prompt": PROMPT,
        "herramientas": HERRAMIENTAS,
        "supervision": dict(POLITICA_SUPERVISION),
        "ensayos": [e.model_dump() for e in ensayos],
    }
    ruta = directorio / "plan.json"
    if ruta.exists():
        anterior = json.loads(ruta.read_text())
        if anterior != manifiesto:
            raise ValueError(
                "El plan o el código cambiaron. Usa un nombre nuevo para otra campaña."
            )
    else:
        guardar_json(ruta, manifiesto)
    return directorio, manifiesto


def estado_local(config: ConfiguracionEstudio, caso: str | None = None) -> dict:
    """Observa artefactos locales sin SSH, sin llamadas al modelo y sin editar el plan."""
    directorio = config.directorio_resultados / config.nombre
    ruta_plan = directorio / "plan.json"
    if ruta_plan.exists():
        guardado = json.loads(ruta_plan.read_text())
        plan = [EnsayoPlanificado.model_validate(e) for e in guardado["ensayos"]]
    else:
        plan = planificar(config)
    ensayos = [e for e in plan if caso is None or e.caso_id == caso]
    cerrados = [e for e in ensayos if (directorio / f"{e.id}.json").exists()]
    sin_cierre = []
    fases = {
        "fase_preparacion",
        "fallo_confirmado",
        "fase_agente",
        "agente_terminado",
        "fase_evaluacion",
        "evaluacion",
        "fase_limpieza",
        "fin",
    }
    for ensayo in ensayos:
        diario = directorio / f"{ensayo.id}.jsonl"
        if ensayo in cerrados or not diario.exists():
            continue
        fase = None
        with diario.open() as archivo:
            for linea in archivo:
                try:
                    evento = json.loads(linea)
                except ValueError:
                    continue  # puede coincidir con una escritura en curso
                if evento.get("tipo") in fases:
                    fase = evento["tipo"]
        sin_cierre.append({"ensayo": ensayo.model_dump(), "ultima_fase": fase})
    pendientes = seleccionar_pendientes(ensayos, directorio)
    ruta_diagnostico = directorio / "diagnostico_modelos.json"
    diagnostico = json.loads(ruta_diagnostico.read_text()) if ruta_diagnostico.exists() else {}
    conexion_vigente = (
        diagnostico.get("listo") is True
        and diagnostico.get("huella_fuentes") == huella_fuentes()
        and [f.get("seleccion") for f in diagnostico.get("modelos", [])]
        == [m.model_dump(mode="json") for m in config.modelos]
    )
    ruta_validacion = directorio / "validacion_laboratorio.json"
    informe = json.loads(ruta_validacion.read_text()) if ruta_validacion.exists() else {}
    laboratorio_validado = bool(informe) and validacion_completa(
        informe, config, informe.get("imagen_id")
    )
    return {
        "caso": caso,
        "ensayos_planificados": len(ensayos),
        "ensayos_cerrados": len(cerrados),
        "sin_cierre": sin_cierre,
        "siguiente_asignado": pendientes[0].model_dump() if pendientes else None,
        "sin_pendientes": not pendientes,
        "lectura_local": True,
        "diagnostico_modelos_vigente": conexion_vigente,
        "validacion_laboratorio_documentada": laboratorio_validado,
        "supervision": dict(POLITICA_SUPERVISION),
    }


@asynccontextmanager
async def conexiones(config: ConfiguracionEstudio):
    from contextlib import AsyncExitStack

    hermes = Configuracion()
    motor = crear_motor_base_datos(hermes)
    try:
        fabrica = crear_fabrica_sesiones(motor)
        servidores = {}
        async with fabrica() as sesion:
            for destino in config.servidores:
                servidor = await sesion.scalar(
                    select(Servidor).where(
                        Servidor.nombre == destino.nombre_inventario, Servidor.activo.is_(True)
                    )
                )
                if servidor is None or servidor.sistema_operativo != SistemaOperativo.LINUX:
                    raise ValueError(f"Servidor Linux activo no encontrado: {destino.etiqueta}.")
                servidores[destino.etiqueta] = servidor
        identidades = {(s.direccion, s.puerto_ssh) for s in servidores.values()}
        if len(identidades) != len(servidores):
            raise ValueError("Dos etiquetas apuntan al mismo destino SSH.")
        async with AsyncExitStack() as pila:
            transportes = {
                etiqueta: await pila.enter_async_context(crear_transporte_ssh(s, hermes))
                for etiqueta, s in servidores.items()
            }
            yield transportes
    finally:
        await motor.dispose()


@asynccontextmanager
async def bloquear_hosts(transportes: dict):
    """Exclusión también entre procesos/estaciones: nunca borrar el bloqueo de otro operador."""
    token = secrets.token_hex(20)
    adquiridos = []
    try:
        for etiqueta, transporte in sorted(transportes.items()):
            codigo = (
                "import os;from pathlib import Path;"
                "p=Path.home()/'.cache/hermes-estudios.lock';p.parent.mkdir(mode=0o700,exist_ok=True);"
                "p.mkdir(mode=0o700);"
                f"(p/'propietario').write_text({token!r})"
            )
            resultado = await transporte.ejecutar_comando_controlado(
                shlex.join(["python3", "-I", "-c", codigo]), 10, 1024
            )
            if resultado.codigo_salida != 0:
                raise ValueError(f"Host {etiqueta} bloqueado por otra campaña; revisa el bloqueo.")
            adquiridos.append(transporte)
        yield
    finally:
        for transporte in reversed(adquiridos):
            codigo = (
                "from pathlib import Path;p=Path.home()/'.cache/hermes-estudios.lock';"
                f"assert (p/'propietario').read_text()=={token!r};"
                "(p/'propietario').unlink();p.rmdir()"
            )
            resultado = await transporte.ejecutar_comando_controlado(
                shlex.join(["python3", "-I", "-c", codigo]), 10, 1024
            )
            if resultado.codigo_salida != 0:
                raise RuntimeError("No se pudo liberar un bloqueo de campaña.")


async def procesar(argumentos: argparse.Namespace) -> dict | list:
    if argumentos.comando == "catalogo":
        return [c.model_dump() for c in listar_casos()]
    if argumentos.comando == "esquema":
        return ConfiguracionEstudio.model_json_schema()
    if argumentos.comando == "resumir":
        return exportar(argumentos.directorio)
    if argumentos.comando == "anotar-diagnostico":
        resultados = cargar_resultados(argumentos.directorio)
        if argumentos.ensayo not in {r.ensayo.id for r in resultados}:
            raise ValueError("Ensayo inexistente.")
        if not argumentos.revisor.strip() or not argumentos.justificacion.strip():
            raise ValueError("La revisión requiere revisor y evidencia justificativa.")
        ruta = argumentos.directorio / "anotaciones" / f"{argumentos.ensayo}.json"
        if ruta.exists():
            raise ValueError("Ya existe una revisión; no se sobreescribe la evidencia.")
        guardar_json(
            ruta,
            {
                "correcto": argumentos.correcto == "si",
                "revisor": argumentos.revisor,
                "justificacion": argumentos.justificacion,
                "fecha_utc": datetime.now(UTC).isoformat(),
            },
        )
        return {"anotacion": str(ruta)}
    config = ConfiguracionEstudio.model_validate_json(argumentos.configuracion.read_text())
    caso = resolver_caso(argumentos.caso) if getattr(argumentos, "caso", None) else None
    if caso and config.casos and caso not in config.casos:
        raise ValueError("El caso solicitado no pertenece al plan configurado.")
    if argumentos.comando == "estado":
        return estado_local(config, caso)
    comandos_ensayo = {"ejecutar", "ejecutar-caso", "siguiente"}

    if argumentos.comando in {"construir", "preparar-casos", "preflight", "diagnosticar-modelos"}:
        directorio = config.directorio_resultados / config.nombre
        manifiesto = {}
    else:
        directorio, manifiesto = preparar_plan(config)
    if argumentos.comando == "planificar":
        return {
            "plan": str(directorio / "plan.json"),
            "total_ensayos": manifiesto["total_ensayos"],
            "llamadas_ia": 0,
            "cambios_remotos": 0,
            "modelos_cli": [m.alias for m in config.modelos if m.seleccion_cli],
            "modelos_pendientes_api": [
                m.alias for m in config.modelos if not m.url_base and not m.seleccion_cli
            ],
        }
    if argumentos.comando == "diagnosticar-modelos":
        from aplicacion.servicios.estudios.diagnostico import diagnosticar_modelos

        return await diagnosticar_modelos(config, directorio)
    pendientes = (
        seleccionar_pendientes(
            planificar(config), directorio, caso, argumentos.comando == "siguiente"
        )
        if argumentos.comando in comandos_ensayo
        else []
    )
    if argumentos.comando in comandos_ensayo and not pendientes:
        return estado_local(config, caso)
    if argumentos.comando in comandos_ensayo:
        ruta_diagnostico = directorio / "diagnostico_modelos.json"
        if not ruta_diagnostico.exists():
            raise ValueError("Ejecuta diagnosticar-modelos antes de iniciar ensayos.")
        diagnostico = json.loads(ruta_diagnostico.read_text())
        diagnostico_vigente = (
            diagnostico.get("huella_fuentes") == huella_fuentes()
            and [f.get("seleccion") for f in diagnostico.get("modelos", [])]
            == [m.model_dump(mode="json") for m in config.modelos]
            and all(
                f.get("estado") in {"correcto", "incompleto", "error"}
                for f in diagnostico.get("modelos", [])
            )
        )
        if not diagnostico_vigente or (
            not diagnostico.get("listo")
            and not getattr(argumentos, "permitir_diagnostico_parcial", False)
        ):
            if not diagnostico_vigente:
                raise ValueError(
                    "Diagnóstico de modelos incompleto o desactualizado; repite diagnosticar-modelos."
                )
            raise ValueError(
                "El diagnóstico detectó perfiles fallidos; usa --permitir-diagnostico-parcial "
                "para conservarlos como resultados del ensayo."
            )
        pendientes_api = [
            m.alias
            for m in config.modelos
            if not m.seleccion_cli and (not m.url_base or not m.variable_clave)
        ]
        if pendientes_api:
            raise ValueError(
                "Falta vincular la API de los modelos elegidos: "
                + ", ".join(pendientes_api)
                + ". La selección se conserva; no se usarán modelos sustitutos."
            )
        for modelo in config.modelos:
            if modelo.seleccion_cli:
                continue
            if not os.environ.get(modelo.variable_clave) or "REEMPLAZAR" in modelo.modelo:
                raise ValueError(
                    f"Configura el modelo exacto y la variable {modelo.variable_clave}."
                )
        # Un diario sin resultado indica interrupción: no repetir cobros en silencio.
        for ensayo in planificar(config):
            if (directorio / f"{ensayo.id}.jsonl").exists() and not (
                directorio / f"{ensayo.id}.json"
            ).exists():
                raise ValueError(
                    "Hay un ensayo interrumpido. Revisa su diario y usa una campaña nueva."
                )
    async with conexiones(config) as transportes:
        async with bloquear_hosts(transportes):
            if argumentos.comando in {"construir", "preparar-casos"}:

                async def construir(etiqueta, transporte):
                    salida = await construir_imagen(transporte, config.imagen_laboratorio)
                    return etiqueta, json.loads(salida)

                construcciones = dict(
                    await asyncio.gather(
                        *(construir(etiqueta, t) for etiqueta, t in transportes.items())
                    )
                )
                informe = {
                    "imagen": config.imagen_laboratorio,
                    "hosts": construcciones,
                    "metodo": "construccion_independiente",
                    "casos": 32,
                }
                guardar_json(directorio / "preparacion_casos.json", informe)
                return informe
            inventarios = {
                etiqueta: await LaboratorioDocker(t, config.imagen_laboratorio).preflight()
                for etiqueta, t in transportes.items()
            }
            if any(i["receta_sha256"] != huella_receta() for i in inventarios.values()):
                raise ValueError(
                    "La receta instalada difiere: ejecuta preparar-casos en ambas VPS."
                )
            if (
                len(
                    {
                        (i.get("paquetes_sha256"), tuple(i.get("base_digest", [])))
                        for i in inventarios.values()
                    }
                )
                != 1
            ):
                raise ValueError(
                    "Las dependencias instaladas difieren entre VPS; revisa la preparación."
                )
            if argumentos.comando == "preflight":
                return inventarios
            imagen_id = {e: i["imagen_id"] for e, i in inventarios.items()}
            if argumentos.comando == "validar-laboratorio":
                validacion = {
                    etiqueta: await validar_laboratorio(t, imagen_id[etiqueta], config.casos)
                    for etiqueta, t in transportes.items()
                }
                informe = {
                    "imagen_id": imagen_id,
                    "huella_fuentes": huella_fuentes(),
                    "huella_catalogo": huella_catalogo(),
                    "hosts": validacion,
                }
                guardar_json(directorio / "validacion_laboratorio.json", informe)
                if not validacion_completa(informe, config, imagen_id):
                    raise RuntimeError(
                        "La validación técnica falló; revisa validacion_laboratorio.json."
                    )
                return informe
            ruta_validacion = directorio / "validacion_laboratorio.json"
            if not ruta_validacion.exists() or not validacion_completa(
                json.loads(ruta_validacion.read_text()), config, imagen_id
            ):
                raise ValueError(
                    "Primero valida todos los casos seleccionados con validar-laboratorio."
                )
            modelos = {m.alias: m for m in config.modelos}
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(
                    total=None, sock_read=config.presupuesto.espera_inactividad_segundos
                )
            ) as sesion_http:
                for ensayo in pendientes:
                    modelo = modelos[ensayo.modelo_alias]
                    laboratorio = LaboratorioDocker(
                        transportes[ensayo.servidor_etiqueta], imagen_id[ensayo.servidor_etiqueta]
                    )
                    resultado = await ejecutar_ensayo(
                        config,
                        ensayo,
                        modelo,
                        ClienteModelo(
                            modelo, sesion_http, config.presupuesto.espera_inactividad_segundos
                        ),
                        laboratorio,
                        directorio,
                    )
                    print(
                        json.dumps(
                            {
                                "ensayo": ensayo.id,
                                "orden": ensayo.orden,
                                "total": manifiesto["total_ensayos"],
                                "estado": resultado.estado,
                            }
                        ),
                        flush=True,
                    )
                    exportar(directorio)
                    if config.exigir_uso_tokens and resultado.llamadas_sin_uso:
                        raise RuntimeError(
                            "Campaña detenida: una llamada no informó tokens; "
                            "revisa su resultado antes de iniciar más ensayos."
                        )
                    if resultado.estado in {
                        "error_infraestructura",
                        "cancelado",
                    }:
                        raise RuntimeError(
                            "Campaña detenida por fallo de infraestructura/cancelación. "
                            "Revisa los artefactos."
                        )
    if argumentos.comando in {"siguiente", "ejecutar-caso"}:
        return estado_local(config, caso)
    return exportar(directorio)


def validacion_completa(
    informe: dict, config: ConfiguracionEstudio, imagen_id: str | dict[str, str]
) -> bool:
    casos = set(config.casos or [c.id for c in listar_casos()])
    if (
        informe.get("imagen_id") != imagen_id
        or informe.get("huella_fuentes") != huella_fuentes()
        or informe.get("huella_catalogo") != huella_catalogo()
    ):
        return False
    for servidor in config.servidores:
        filas = informe.get("hosts", {}).get(servidor.etiqueta, [])
        if len(filas) != len(casos) or {f.get("caso") for f in filas} != casos:
            return False
        if any(
            not all(
                f.get(k) is True
                for k in ("baseline", "fallo_detectado", "reparacion_referencia", "limpieza")
            )
            for f in filas
        ):
            return False
    return True


def principal() -> None:
    argumentos = crear_analizador().parse_args()
    try:
        respuesta = asyncio.run(procesar(argumentos))
    except (ValueError, RuntimeError) as error:
        # Mensajes propios limitados; ValidationError puede incluir valores de entrada.
        print(json.dumps({"error": str(error)[:500]}, ensure_ascii=False))
        raise SystemExit(2) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as error:
        print(
            json.dumps(
                {"error": type(error).__name__, "detalle": "Revisa configuración y conectividad."}
            )
        )
        raise SystemExit(2) from None
    print(json.dumps(respuesta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    principal()
