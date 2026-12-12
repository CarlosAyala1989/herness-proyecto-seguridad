"""Cola local de casos: un proceso, un caso y un participante a la vez."""

import argparse
import asyncio
import fcntl
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from aplicacion.comandos.estudios import estado_local, procesar
from aplicacion.esquemas.estudios import ConfiguracionEstudio
from aplicacion.servicios.estudios.archivos import guardar_json
from aplicacion.servicios.estudios.ejecucion import huella_fuentes
from aplicacion.servicios.estudios.informes import cargar_resultados
from aplicacion.servicios.estudios.planificacion import resolver_caso


def leer_cola(ruta: Path) -> list[tuple[Path, ConfiguracionEstudio]]:
    rutas = json.loads(ruta.read_text())["configuraciones"]
    if not rutas:
        raise ValueError("La cola no contiene casos.")
    cola = []
    casos = set()
    directorios = set()
    for valor in rutas:
        archivo = (ruta.parent / valor).resolve()
        config = ConfiguracionEstudio.model_validate_json(archivo.read_text())
        directorio = (config.directorio_resultados / config.nombre).resolve()
        if not config.casos or len(config.casos) != 1:
            raise ValueError("Cada configuración debe contener exactamente un caso.")
        if config.casos[0] in casos or directorio in directorios:
            raise ValueError("La cola repite casos o directorios de resultados.")
        casos.add(config.casos[0])
        directorios.add(directorio)
        cola.append((archivo, config))
    return cola


def actualizar(directorio: Path, **campos: object) -> None:
    ruta = directorio / "estado.json"
    estado = json.loads(ruta.read_text()) if ruta.exists() else {}
    estado.update(campos, actualizado_utc=datetime.now(UTC).isoformat())
    guardar_json(ruta, estado)


def seleccionar_cola(
    ruta: Path, caso: str | None = None
) -> list[tuple[Path, ConfiguracionEstudio]]:
    cola = leer_cola(ruta)
    if caso is None:
        return cola
    identificador = resolver_caso(caso)
    seleccion = [(archivo, config) for archivo, config in cola if config.casos == [identificador]]
    if not seleccion:
        raise ValueError(f"El caso {identificador} no está configurado en esta cola.")
    return seleccion


def consultar_estado(ruta: Path, caso: str | None = None, todos: bool = False) -> dict:
    """Resume archivos locales del alcance explícito o de la última ejecución iniciada."""
    directorio = ruta.parent
    archivo = directorio / "estado.json"
    registro = json.loads(archivo.read_text()) if archivo.exists() else {}
    cola = seleccionar_cola(ruta, caso)
    if caso is None and not todos and registro.get("casos_seleccionados"):
        seleccionados = set(registro["casos_seleccionados"])
        cola = [(p, c) for p, c in cola if c.casos[0] in seleccionados]
    en_marcha = activo(directorio)
    filas = []
    resultados_total = Counter()
    for _, config in cola:
        identificador = config.casos[0]
        local = estado_local(config, identificador)
        resultados = Counter(
            r.estado
            for r in cargar_resultados(
                config.directorio_resultados / config.nombre, incluir_excluidos=True
            )
            if r.ensayo.caso_id == identificador
        )
        resultados_total.update(resultados)
        ejecutandose = en_marcha and registro.get("caso") == identificador
        if local["sin_pendientes"]:
            estado = "completado"
        elif ejecutandose:
            estado = "ejecutando"
        elif local["sin_cierre"]:
            estado = "interrumpido_requiere_revision"
        elif local["ensayos_cerrados"]:
            estado = "parcial"
        else:
            estado = "pendiente"
        filas.append(
            {
                "caso": identificador,
                "estado": estado,
                "ensayos_planificados": local["ensayos_planificados"],
                "ensayos_cerrados": local["ensayos_cerrados"],
                "ensayos_pendientes": local["ensayos_planificados"] - local["ensayos_cerrados"],
                "resultados": dict(resultados),
                "sin_cierre": local["sin_cierre"],
                "siguiente_asignado": local["siguiente_asignado"],
            }
        )
    planificados = sum(f["ensayos_planificados"] for f in filas)
    cerrados = sum(f["ensayos_cerrados"] for f in filas)
    respuesta = dict(registro)
    estado_proceso = registro.get("estado", "sin_iniciar")
    if not en_marcha and estado_proceso in {"iniciando", "ejecutando"}:
        estado_proceso = "interrumpido_requiere_revision"
    alcance = [config.casos[0] for _, config in cola]
    respuesta.update(
        estado_proceso=estado_proceso,
        proceso_activo=en_marcha,
        alcance="caso" if len(alcance) == 1 else "todos",
        casos_seleccionados=alcance,
        parada_solicitada=(directorio / "detener").exists(),
        progreso={
            "casos_total": len(filas),
            "casos_completados": sum(f["estado"] == "completado" for f in filas),
            "ensayos_planificados": planificados,
            "ensayos_cerrados": cerrados,
            "ensayos_pendientes": planificados - cerrados,
            "resultados": dict(resultados_total),
        },
        casos=filas,
    )
    respuesta["estado"] = (
        "completado"
        if filas and cerrados == planificados
        else "ejecutando"
        if any(f["estado"] == "ejecutando" for f in filas)
        else estado_proceso
        if registro.get("casos_seleccionados") == alcance
        else "pendiente"
    )
    return respuesta


def activo(directorio: Path) -> bool:
    directorio.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (directorio / "proceso.lock").open("a") as archivo:
        try:
            fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def iniciar(ruta: Path, directorio: Path, caso: str | None = None) -> dict:
    cola = seleccionar_cola(ruta, caso)
    # Bloquear antes del fork evita dos arranques simultáneos; el hijo hereda el bloqueo.
    directorio.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (directorio / "proceso.lock").open("a") as bloqueo:
        try:
            fcntl.flock(bloqueo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Ya hay una cola ejecutándose; consulta estado.") from None
        for _, config in cola:
            if estado_local(config)["sin_cierre"]:
                raise ValueError(f"{config.nombre}: hay un diario sin cierre; requiere revisión.")
        (directorio / "detener").unlink(missing_ok=True)
        actualizar(
            directorio,
            estado="iniciando",
            caso=None,
            fase=None,
            error=None,
            casos_seleccionados=[config.casos[0] for _, config in cola],
            total_casos=len(cola),
            posicion=0,
            ultimo_caso_completado=None,
        )
        descriptor = os.open(
            directorio / "campana.log", os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600
        )
        with os.fdopen(descriptor, "a") as registro:
            proceso = subprocess.Popen(  # noqa: S603
                [
                    sys.executable,
                    "-u",
                    "-m",
                    "aplicacion.comandos.campana",
                    "trabajador",
                    "--cola",
                    str(ruta),
                    "--bloqueo-fd",
                    str(bloqueo.fileno()),
                    *(["--caso", cola[0][1].casos[0]] if caso is not None else []),
                ],
                stdin=subprocess.DEVNULL,
                stdout=registro,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                pass_fds=(bloqueo.fileno(),),
            )
    return {
        "pid": proceso.pid,
        "registro": str(directorio / "campana.log"),
        "casos_seleccionados": [config.casos[0] for _, config in cola],
        "mensaje": "Cola iniciada en segundo plano, un caso a la vez.",
    }


async def ejecutar_cola(ruta: Path, directorio: Path, caso: str | None = None) -> None:
    cola = seleccionar_cola(ruta, caso)
    huella = huella_fuentes()
    diagnostico = None
    actualizar(
        directorio,
        estado="ejecutando",
        pid=os.getpid(),
        total_casos=len(cola),
        casos_seleccionados=[config.casos[0] for _, config in cola],
    )

    async def paso(comando: str, archivo: Path, caso: str) -> dict:
        actualizar(directorio, caso=caso, fase=comando)
        print(json.dumps({"caso": caso, "fase": comando}), flush=True)
        return await procesar(
            argparse.Namespace(comando=comando, configuracion=archivo, caso=caso, confirmar=True)
        )

    for indice, (archivo, config) in enumerate(cola, 1):
        if (directorio / "detener").exists():
            actualizar(directorio, estado="detenido", fase="entre_casos")
            return
        if huella_fuentes() != huella:
            raise ValueError("El código experimental cambió durante la cola; requiere revisión.")
        caso = config.casos[0]
        estado = estado_local(config, caso)
        if estado["sin_cierre"]:
            raise ValueError(f"{caso}: diario sin cierre; no se repetirá el ensayo.")
        actualizar(directorio, caso=caso, posicion=indice)
        if estado["sin_pendientes"]:
            continue
        await paso("planificar", archivo, caso)
        destino = config.directorio_resultados / config.nombre
        if not estado["diagnostico_modelos_vigente"]:
            # El diagnóstico depende de fuentes y perfiles, no del incidente.
            seleccion = [m.model_dump(mode="json") for m in config.modelos]
            if not diagnostico or [m.get("seleccion") for m in diagnostico["modelos"]] != seleccion:
                diagnostico = await paso("diagnosticar-modelos", archivo, caso)
            if not diagnostico.get("listo") or diagnostico.get("huella_fuentes") != huella:
                raise ValueError("Diagnóstico de proveedores incompleto; consulta el registro.")
            guardar_json(destino / "diagnostico_modelos.json", diagnostico)
        if not estado["validacion_laboratorio_documentada"]:
            await paso("validar-laboratorio", archivo, caso)
        await paso("ejecutar-caso", archivo, caso)
        final = estado_local(config, caso)
        if final["sin_cierre"] or not final["sin_pendientes"]:
            raise ValueError(f"{caso}: no se cerraron todos los ensayos; requiere revisión.")
        actualizar(directorio, ultimo_caso_completado=caso, fase="caso_completado")
    actualizar(directorio, estado="completado", fase="fin")


def trabajar(ruta: Path, directorio: Path, descriptor: int, caso: str | None = None) -> int:
    # Mantener el descriptor abierto conserva la exclusión durante toda la campaña.
    os.fstat(descriptor)
    try:
        asyncio.run(ejecutar_cola(ruta, directorio, caso))
    except Exception as error:
        actualizar(directorio, estado="error", error=str(error)[:500])
        print(f"Campaña detenida: {type(error).__name__}: {str(error)[:500]}", flush=True)
        return 1
    finally:
        os.close(descriptor)
    return 0
