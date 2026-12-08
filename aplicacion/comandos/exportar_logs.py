"""Exporta a CSV los historiales disponibles de Hermes."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text

from aplicacion.base_datos import crear_motor_base_datos
from aplicacion.configuracion import Configuracion

UNIDADES_HERMES = ("api", "telegram", "slack", "monitoreo", "tareas")
PRIORIDADES_JOURNAL = {
    "0": "emergencia",
    "1": "alerta",
    "2": "critico",
    "3": "error",
    "4": "aviso",
    "5": "notificacion",
    "6": "informacion",
    "7": "depuracion",
}

PATRONES_SENSIBLES = (
    (
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
            re.IGNORECASE | re.DOTALL,
        ),
        "[CLAVE_PRIVADA_REDACTADA]",
    ),
    (
        re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]+=*", re.IGNORECASE),
        "Bearer [DATO_SENSIBLE_REDACTADO]",
    ),
    (
        re.compile(
            r"\b(?:password|passwd|contrasena|contraseña|token|secret|api[_-]?key|authorization)"
            r"\b[\"']?\s*[:=]\s*(?:\"[^\"]*\"|'[^']*'|[^\s,;}]+)",
            re.IGNORECASE,
        ),
        "[DATO_SENSIBLE_REDACTADO]",
    ),
    (re.compile(r"\b\d{7,}:[A-Za-z0-9_-]{20,}\b"), "[TOKEN_TELEGRAM_REDACTADO]"),
    (re.compile(r"\bx(?:ox[baprs]|app)-[A-Za-z0-9-]{15,}\b"), "[TOKEN_SLACK_REDACTADO]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "[TOKEN_API_REDACTADO]"),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        "[TOKEN_JWT_REDACTADO]",
    ),
    (re.compile(r"(://[^:/\s]+:)[^@/\s]+(@)", re.IGNORECASE), r"\1[REDACTADO]\2"),
)


@dataclass(frozen=True, slots=True)
class FuentePersistente:
    """Consulta, columnas y metadatos de una tabla con historial."""

    clave: str
    nombre: str
    archivo: str
    tabla: str
    consulta: str
    columnas: tuple[str, ...]
    fecha_orden: str
    descripcion: str


FUENTES_PERSISTENTES = (
    FuentePersistente(
        clave="auditoria",
        nombre="Auditoría de acciones",
        archivo="auditoria.csv",
        tabla="registros_auditoria",
        consulta="""
            SELECT id_registro_auditoria, id_usuario, nombre_usuario, accion,
                   tipo_recurso, id_recurso, resultado, canal, detalle, direccion_origen,
                   identificador_solicitud, creado_en
            FROM registros_auditoria
            ORDER BY creado_en ASC, id_registro_auditoria ASC
        """,
        columnas=(
            "id_registro_auditoria",
            "creado_en",
            "id_usuario",
            "nombre_usuario",
            "accion",
            "tipo_recurso",
            "id_recurso",
            "resultado",
            "canal",
            "detalle",
            "direccion_origen",
            "identificador_solicitud",
        ),
        fecha_orden="creado_en",
        descripcion=(
            "Autenticación, permisos, inventario, conexiones SSH, operaciones remotas, archivos, "
            "tareas, alertas, mensajería, IA y despliegues."
        ),
    ),
    FuentePersistente(
        clave="alertas",
        nombre="Episodios del monitor",
        archivo="alertas.csv",
        tabla="alertas",
        consulta="""
            SELECT id_alerta, id_servidor, nombre_servidor, tipo, identificador_objetivo,
                   estado, mensaje_apertura, mensaje_recuperacion, valor_observado, umbral,
                   detectada_en, ultima_observacion_en, recuperada_en
            FROM alertas
            ORDER BY detectada_en ASC, id_alerta ASC
        """,
        columnas=(
            "id_alerta",
            "detectada_en",
            "ultima_observacion_en",
            "recuperada_en",
            "id_servidor",
            "nombre_servidor",
            "tipo",
            "identificador_objetivo",
            "estado",
            "mensaje_apertura",
            "mensaje_recuperacion",
            "valor_observado",
            "umbral",
        ),
        fecha_orden="detectada_en",
        descripcion=(
            "Aperturas, observaciones y recuperaciones por disponibilidad, métricas o servicios."
        ),
    ),
    FuentePersistente(
        clave="notificaciones_alertas",
        nombre="Entregas de alertas",
        archivo="notificaciones_alertas.csv",
        tabla="notificaciones_alertas",
        consulta="""
            SELECT id_notificacion_alerta, id_alerta, id_identidad_mensajeria, canal,
                   fase, estado, intentos, ultimo_error, creada_en, ultimo_intento_en, enviada_en
            FROM notificaciones_alertas
            ORDER BY creada_en ASC, id_notificacion_alerta ASC
        """,
        columnas=(
            "id_notificacion_alerta",
            "creada_en",
            "ultimo_intento_en",
            "enviada_en",
            "id_alerta",
            "id_identidad_mensajeria",
            "canal",
            "fase",
            "estado",
            "intentos",
            "ultimo_error",
        ),
        fecha_orden="creada_en",
        descripcion="Canal, fase, intentos y resultado de entrega de alertas.",
    ),
    FuentePersistente(
        clave="ejecuciones_tareas",
        nombre="Ejecuciones programadas",
        archivo="ejecuciones_tareas.csv",
        tabla="ejecuciones_tareas",
        consulta="""
            SELECT id_ejecucion_tarea, id_tarea_programada, programada_para, iniciada_en,
                   finalizada_en, estado, resumen_resultado, detalle_error
            FROM ejecuciones_tareas
            ORDER BY iniciada_en ASC, id_ejecucion_tarea ASC
        """,
        columnas=(
            "id_ejecucion_tarea",
            "id_tarea_programada",
            "programada_para",
            "iniciada_en",
            "finalizada_en",
            "estado",
            "resumen_resultado",
            "detalle_error",
        ),
        fecha_orden="iniciada_en",
        descripcion="Inicio, final, estado, resumen y errores controlados de cada ejecución.",
    ),
    FuentePersistente(
        clave="notificaciones_tareas",
        nombre="Entregas de tareas",
        archivo="notificaciones_tareas.csv",
        tabla="notificaciones_tareas",
        consulta="""
            SELECT id_notificacion_tarea, id_ejecucion_tarea, id_identidad_mensajeria,
                   canal, estado, intentos, ultimo_error, creada_en, ultimo_intento_en, enviada_en
            FROM notificaciones_tareas
            ORDER BY creada_en ASC, id_notificacion_tarea ASC
        """,
        columnas=(
            "id_notificacion_tarea",
            "creada_en",
            "ultimo_intento_en",
            "enviada_en",
            "id_ejecucion_tarea",
            "id_identidad_mensajeria",
            "canal",
            "estado",
            "intentos",
            "ultimo_error",
        ),
        fecha_orden="creada_en",
        descripcion="Intentos y resultado de avisos de tareas por Telegram o Slack.",
    ),
    FuentePersistente(
        clave="despliegues",
        nombre="Historial de despliegues",
        archivo="despliegues.csv",
        tabla="despliegues_aplicaciones",
        consulta="""
            SELECT d.id_despliegue_aplicacion, d.id_aplicacion_administrada,
                   a.nombre AS nombre_aplicacion, s.nombre AS nombre_servidor, d.id_usuario,
                   d.nombre_usuario, d.version, d.version_anterior, d.ruta_artefacto,
                   d.ruta_respaldo, d.hash_respaldo_sha256, d.hash_sha256, d.estado,
                   d.detalle_resultado, d.iniciado_en, d.finalizado_en, d.revertido_en
            FROM despliegues_aplicaciones AS d
            LEFT JOIN aplicaciones_administradas AS a
              ON a.id_aplicacion_administrada = d.id_aplicacion_administrada
            LEFT JOIN servidores AS s ON s.id_servidor = a.id_servidor
            ORDER BY d.iniciado_en ASC, d.id_despliegue_aplicacion ASC
        """,
        columnas=(
            "id_despliegue_aplicacion",
            "iniciado_en",
            "finalizado_en",
            "revertido_en",
            "id_aplicacion_administrada",
            "nombre_aplicacion",
            "nombre_servidor",
            "id_usuario",
            "nombre_usuario",
            "version",
            "version_anterior",
            "estado",
            "detalle_resultado",
            "ruta_artefacto",
            "ruta_respaldo",
            "hash_sha256",
            "hash_respaldo_sha256",
        ),
        fecha_orden="iniciado_en",
        descripcion="Versión, destino, resultado, respaldo, hashes y reversiones.",
    ),
)


def _texto_seguro(valor: Any) -> str:
    """Serializa valores, elimina secretos reconocibles y evita fórmulas CSV."""

    if valor is None:
        return ""
    if isinstance(valor, datetime):
        valor = valor.isoformat(sep=" ", timespec="seconds")
    elif isinstance(valor, (dict, list, tuple)):
        valor = json.dumps(valor, ensure_ascii=False, sort_keys=True, default=str)
    elif isinstance(valor, bool):
        return "true" if valor else "false"
    else:
        valor = str(valor)

    valor = valor.replace("\x00", "")
    for patron, reemplazo in PATRONES_SENSIBLES:
        valor = patron.sub(reemplazo, valor)
    if valor.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        valor = "'" + valor
    return valor


def _escribir_csv(
    directorio: Path, nombre: str, columnas: tuple[str, ...], filas: list[dict]
) -> int:
    """Escribe una tabla compatible con Excel, privada y con encabezados aun vacía."""

    ruta = directorio / nombre
    with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(
            archivo,
            fieldnames=columnas,
            extrasaction="ignore",
            lineterminator="\r\n",
        )
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({columna: _texto_seguro(fila.get(columna)) for columna in columnas})
    os.chmod(ruta, 0o600)
    return len(filas)


async def _consultar_historiales() -> tuple[dict[str, list[dict]], dict[str, str]]:
    """Lee las tablas de historial con consultas de solo lectura."""

    motor = crear_motor_base_datos(Configuracion())
    datos: dict[str, list[dict]] = {}
    estados: dict[str, str] = {}
    try:
        async with motor.connect() as conexion:
            tablas = {str(fila[0]) for fila in (await conexion.execute(text("SHOW TABLES"))).all()}
            for fuente in FUENTES_PERSISTENTES:
                if fuente.tabla not in tablas:
                    datos[fuente.clave] = []
                    estados[fuente.clave] = "Tabla no encontrada"
                    continue
                resultado = await conexion.execute(text(fuente.consulta))
                datos[fuente.clave] = [dict(fila._mapping) for fila in resultado.all()]
                estados[fuente.clave] = "Consultado"
    finally:
        await motor.dispose()
    return datos, estados


def _leer_journal() -> tuple[list[dict[str, str]], dict[str, str]]:
    """Recopila las entradas disponibles de los cinco servicios Hermes."""

    filas: list[dict[str, str]] = []
    estados: dict[str, str] = {}
    for ambito in ("sistema", "usuario"):
        for nombre_unidad in UNIDADES_HERMES:
            unidad = f"hermes-{nombre_unidad}.service"
            comando = ["journalctl", "--no-pager", "--output=json", "-u", unidad]
            if ambito == "usuario":
                comando.insert(1, "--user")
            clave = f"{ambito}:{unidad}"
            try:
                # El ejecutable y todos los argumentos vienen de constantes del módulo.
                proceso = subprocess.run(  # noqa: S603
                    comando,
                    check=False,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            except FileNotFoundError:
                estados[clave] = "journalctl no está instalado"
                continue
            except OSError:
                estados[clave] = "No se pudo leer el journal"
                continue

            if proceso.returncode != 0:
                estados[clave] = "journalctl devolvió un error"
                continue
            if proceso.stderr and any(
                frase in proceso.stderr.lower()
                for frase in ("permission denied", "insufficient permissions", "no journal files")
            ):
                estados[clave] = "Acceso al journal no disponible"
                continue

            cantidad_anterior = len(filas)
            for linea in proceso.stdout.splitlines():
                try:
                    registro = json.loads(linea)
                    microsegundos = int(registro.get("__REALTIME_TIMESTAMP", "0"))
                    fecha = (
                        datetime.fromtimestamp(microsegundos / 1_000_000, UTC).isoformat(
                            timespec="seconds"
                        )
                        if microsegundos
                        else ""
                    )
                    filas.append(
                        {
                            "fecha_utc": fecha,
                            "prioridad": PRIORIDADES_JOURNAL.get(
                                str(registro.get("PRIORITY", "")),
                                str(registro.get("PRIORITY", "")),
                            ),
                            "ambito": ambito,
                            "unidad": unidad,
                            "proceso": str(
                                registro.get("SYSLOG_IDENTIFIER", registro.get("_COMM", ""))
                            ),
                            "mensaje": str(registro.get("MESSAGE", "")),
                            "_orden": str(microsegundos).zfill(20),
                        }
                    )
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue

            cantidad = len(filas) - cantidad_anterior
            estados[clave] = "Con registros" if cantidad else "Sin entradas disponibles"

    filas.sort(key=lambda fila: (fila["_orden"], fila["ambito"], fila["unidad"]))
    for fila in filas:
        del fila["_orden"]
    return filas, estados


def _crear_directorio_exportacion() -> Path:
    """Crea una carpeta nueva dentro del área privada ignorada por Git."""

    raiz = Path.cwd()
    if not (raiz / "pyproject.toml").is_file():
        raise FileNotFoundError("Ejecuta el comando desde la carpeta raíz del repositorio.")

    secretos = raiz / ".secretos"
    secretos.mkdir(mode=0o700, exist_ok=True)
    nombre = "exportacion_logs_" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")
    destino = secretos / nombre
    destino.mkdir(mode=0o700, exist_ok=False)
    os.chmod(destino, 0o700)
    return destino


def _filas_inventario(
    conteos: dict[str, int],
    estados_bd: dict[str, str],
    error_bd: str | None,
    estados_journal: dict[str, str],
) -> list[dict[str, str | int]]:
    """Resume fuentes, persistencia, eventos y estado de cada exportación."""

    filas: list[dict[str, str | int]] = []
    for fuente in FUENTES_PERSISTENTES:
        cantidad = conteos.get(fuente.clave, 0)
        estado_bd = estados_bd.get(fuente.clave, "No consultado")
        if error_bd:
            estado = "Base de datos no disponible"
            notas = error_bd
        elif estado_bd == "Tabla no encontrada":
            estado = "Tabla no encontrada"
            notas = "Aplica las migraciones de Hermes para crear esta fuente."
        elif cantidad:
            estado = "Exportado"
            notas = ""
        else:
            estado = "Sin registros actuales"
            notas = ""
        filas.append(
            {
                "fuente": fuente.nombre,
                "archivo_csv": fuente.archivo,
                "almacenamiento": f"MariaDB: {fuente.tabla}",
                "eventos": fuente.descripcion,
                "registros": cantidad,
                "orden": f"{fuente.fecha_orden} ascendente",
                "estado": estado,
                "notas": notas,
            }
        )

    total_journal = conteos.get("journal", 0)
    fallos_journal = [
        clave
        for clave, estado in estados_journal.items()
        if any(
            marca in estado.lower()
            for marca in ("error", "no se pudo", "no disponible", "no está instalado")
        )
    ]
    if fallos_journal:
        estado_journal = "Exportado parcialmente" if total_journal else "Journal no disponible"
        notas_journal = (
            "Fuentes sin acceso: "
            + ", ".join(fallos_journal)
            + ". Revisa permisos y unidades instaladas."
        )
    elif total_journal:
        estado_journal = "Exportado"
        notas_journal = ""
    else:
        estado_journal = "Sin entradas disponibles"
        notas_journal = "Puede que las unidades no existan o no tengan eventos retenidos."

    filas.append(
        {
            "fuente": "Registro técnico de servicios",
            "archivo_csv": "registros_tecnicos.csv",
            "almacenamiento": "Journal de systemd, ámbitos sistema y usuario",
            "eventos": (
                "Inicio y parada, información, avisos, errores y excepciones de API, Telegram, "
                "Slack, monitoreo y tareas."
            ),
            "registros": total_journal,
            "orden": "fecha_utc ascendente",
            "estado": estado_journal,
            "notas": notas_journal,
        }
    )
    filas.append(
        {
            "fuente": "Archivos .log propios",
            "archivo_csv": "",
            "almacenamiento": "No configurado: Hermes escribe registros técnicos al journal.",
            "eventos": "La salida interactiva de instaladores y comandos no se conserva como historial.",
            "registros": 0,
            "orden": "No aplica",
            "estado": "No se encontraron archivos .log",
            "notas": "Los registros de Docker/MariaDB son externos a los logs propios de Hermes.",
        }
    )
    return filas


async def _exportar(directorio: Path) -> tuple[dict[str, int], str | None, dict[str, str]]:
    """Genera los CSV de base de datos, journal e inventario."""

    conteos: dict[str, int] = {}
    error_bd: str | None = None
    estados_bd: dict[str, str] = {}
    try:
        datos_bd, estados_bd = await _consultar_historiales()
    except Exception as error:
        datos_bd = {fuente.clave: [] for fuente in FUENTES_PERSISTENTES}
        error_bd = f"No se pudo consultar MariaDB ({type(error).__name__})."

    for fuente in FUENTES_PERSISTENTES:
        conteos[fuente.clave] = _escribir_csv(
            directorio,
            fuente.archivo,
            fuente.columnas,
            datos_bd.get(fuente.clave, []),
        )

    filas_journal, estados_journal = _leer_journal()
    conteos["journal"] = _escribir_csv(
        directorio,
        "registros_tecnicos.csv",
        ("fecha_utc", "prioridad", "ambito", "unidad", "proceso", "mensaje"),
        filas_journal,
    )
    filas_catalogo = _filas_inventario(conteos, estados_bd, error_bd, estados_journal)
    conteos["inventario"] = _escribir_csv(
        directorio,
        "inventario_logs.csv",
        (
            "fuente",
            "archivo_csv",
            "almacenamiento",
            "eventos",
            "registros",
            "orden",
            "estado",
            "notas",
        ),
        filas_catalogo,
    )
    return conteos, error_bd, estados_journal


def principal() -> None:
    """Exporta todos los historiales disponibles a una carpeta privada."""

    analizador = argparse.ArgumentParser(
        description=(
            "Exporta los historiales de Hermes a CSV privados dentro de .secretos/. "
            "Ejecuta desde la carpeta raíz del repositorio."
        ),
        epilog="Ejemplo: .venv/bin/python -m aplicacion.comandos.exportar_logs",
    )
    analizador.parse_args()

    mascara_anterior = os.umask(0o077)
    try:
        try:
            directorio = _crear_directorio_exportacion()
        except OSError as error:
            print(str(error), file=sys.stderr)
            raise SystemExit(1) from None

        conteos, error_bd, estados_journal = asyncio.run(_exportar(directorio))
    finally:
        os.umask(mascara_anterior)

    print(f"CSV generados en: {directorio}")
    for clave, cantidad in conteos.items():
        print(f"{clave}: {cantidad} registros")
    if error_bd:
        print(error_bd, file=sys.stderr)
        print(
            "Las fuentes de base de datos quedaron con encabezados vacíos; revisa .env y MariaDB.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if any(
        marca in estado.lower()
        for estado in estados_journal.values()
        for marca in ("error", "no se pudo", "no disponible", "no está instalado")
    ):
        print(
            "El journal tuvo fuentes no disponibles. Consulta inventario_logs.csv para el detalle.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    principal()
