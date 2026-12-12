"""Guion remoto para Python 3.9+ en Linux; usa exclusivamente la biblioteca estándar."""

import json
import os
import platform
import re
import signal
import subprocess
import sys
from pathlib import Path


def memoria() -> dict[str, int]:
    return {
        p[0].rstrip(":"): int(p[1]) * 1024
        for linea in Path("/proc/meminfo").read_text().splitlines()
        if len(p := linea.split()) >= 2 and p[1].isdigit()
    }


def capacidad() -> dict[str, object]:
    ram = memoria()
    rutas = ["/"]
    virtuales = {
        "proc",
        "sysfs",
        "devtmpfs",
        "tmpfs",
        "devpts",
        "cgroup",
        "cgroup2",
        "securityfs",
        "debugfs",
        "tracefs",
        "pstore",
        "mqueue",
        "hugetlbfs",
        "configfs",
        "fusectl",
        "binfmt_misc",
        "autofs",
        "rpc_pipefs",
    }
    for linea in Path("/proc/self/mountinfo").read_text().splitlines():
        partes = linea.split()
        separador = partes.index("-")
        if partes[separador + 1] not in virtuales:
            ruta = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), partes[4])
            if ruta not in rutas:
                rutas.append(ruta)
    volumenes, dispositivos = [], set()
    for ruta in rutas:
        try:
            dispositivo = os.stat(ruta).st_dev
            if dispositivo in dispositivos:
                continue
            datos = os.statvfs(ruta)
            if not datos.f_blocks:
                continue
            dispositivos.add(dispositivo)
            volumenes.append(
                {
                    "montaje": ruta,
                    "total_bytes": datos.f_blocks * datos.f_frsize,
                    "usado_bytes": (datos.f_blocks - datos.f_bfree) * datos.f_frsize,
                    "disponible_bytes": max(0, datos.f_bavail) * datos.f_frsize,
                }
            )
        except OSError:
            continue
    discos = []
    for ruta in Path("/sys/class/block").iterdir():
        if (ruta / "partition").exists() or ruta.name.startswith(("loop", "ram", "dm-", "md")):
            continue
        try:
            discos.append(
                {"nombre": ruta.name, "total_bytes": int((ruta / "size").read_text()) * 512}
            )
        except OSError:
            continue
    modelo = platform.machine()
    for linea in Path("/proc/cpuinfo").read_text().splitlines():
        if linea.startswith(("model name", "Hardware")):
            modelo = linea.partition(":")[2].strip()
            break
    return {
        "cpu_logicas": os.cpu_count() or 1,
        "cpu_modelo": modelo[:200],
        "arquitectura": platform.machine(),
        "memoria_total_bytes": ram["MemTotal"],
        "memoria_disponible_bytes": ram.get("MemAvailable", ram.get("MemFree", 0)),
        "swap_total_bytes": ram["SwapTotal"],
        "swap_disponible_bytes": ram["SwapFree"],
        "volumenes": volumenes[:100],
        "discos_fisicos": discos[:100],
    }


def datos_proceso(pid: int) -> tuple[dict[str, object], int]:
    texto = Path(f"/proc/{pid}/stat").read_text()
    inicio, fin = texto.index("("), texto.rindex(")")
    campos = texto[fin + 2 :].split()
    arranque = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    return (
        {
            "id_proceso": pid,
            "nombre": texto[inicio + 1 : fin][:200],
            "memoria_bytes": max(0, int(campos[21])) * os.sysconf("SC_PAGE_SIZE"),
            "cpu_segundos": (int(campos[11]) + int(campos[12])) / os.sysconf("SC_CLK_TCK"),
            "identidad_inicio": f"{arranque}:{campos[19]}",
        },
        int(campos[1]),
    )


def listar_procesos(limite: int) -> dict[str, object]:
    procesos = []
    for ruta in Path("/proc").iterdir():
        if not ruta.name.isdigit():
            continue
        try:
            procesos.append(datos_proceso(int(ruta.name))[0])
        except (OSError, ValueError, IndexError):
            continue
    procesos.sort(key=lambda p: p["memoria_bytes"], reverse=True)
    return {"procesos": procesos[:limite], "total": len(procesos)}


def detener_proceso(parametros: dict[str, object]) -> dict[str, object]:
    pid = parametros["id_proceso"]
    # Se protege la cadena de procesos que transporta la propia conexión SSH.
    ancestros, actual = set(), os.getpid()
    while actual > 1 and actual not in ancestros:
        ancestros.add(actual)
        try:
            _, actual = datos_proceso(actual)
        except (OSError, ValueError, IndexError):
            break
    if pid <= 1 or pid in ancestros:
        return {"error": "proceso_protegido"}
    if not hasattr(os, "pidfd_open") or not hasattr(signal, "pidfd_send_signal"):
        return {"error": "operacion_no_disponible"}
    try:
        descriptor = os.pidfd_open(pid)
        try:
            proceso, _ = datos_proceso(pid)
            if proceso["identidad_inicio"] != parametros["identidad_inicio"]:
                return {"error": "proceso_cambiado"}
            # Los hilos del kernel no tienen ejecutable. Se evita señalarlos.
            if not Path(f"/proc/{pid}/exe").exists() or proceso["nombre"] in {
                "systemd",
                "init",
                "sshd",
                "systemd-logind",
                "dbus-daemon",
            }:
                return {"error": "proceso_protegido"}
            forzar = parametros.get("forzar", False)
            signal.pidfd_send_signal(descriptor, signal.SIGKILL if forzar else signal.SIGTERM)
            return {"id_proceso": pid, "estado": "senal_enviada", "forzado": forzar}
        finally:
            os.close(descriptor)
    except (ProcessLookupError, FileNotFoundError):
        return {"error": "proceso_no_encontrado"}
    except PermissionError:
        return {"error": "permiso_sistema_denegado"}


def registros(codigo: str, limite: int) -> dict[str, object]:
    comandos = {
        "consultar_red": ["ss", "-H", "-lntu"],
        "listar_servicios_fallidos": [
            "systemctl",
            "--failed",
            "--type=service",
            "--no-pager",
            "--no-legend",
        ],
        "consultar_eventos": [
            "journalctl",
            "--system",
            "--no-pager",
            "--quiet",
            "--output=short-iso",
            "-n",
            str(limite),
        ],
    }
    try:
        resultado = subprocess.run(  # noqa: S603 - catálogo cerrado, argumentos validados, sin shell
            comandos[codigo], capture_output=True, text=True, timeout=8, check=False
        )
    except FileNotFoundError:
        return {"error": "operacion_no_disponible"}
    if resultado.returncode:
        return {"error": "operacion_fallida"}
    return {
        "fuente": comandos[codigo][0],
        "registros": [linea[:500] for linea in resultado.stdout.splitlines()[:limite]],
    }


def principal() -> None:
    codigo, parametros = sys.argv[1], json.loads(sys.argv[2])
    try:
        if codigo == "obtener_capacidad":
            datos = capacidad()
        elif codigo == "listar_procesos":
            datos = listar_procesos(parametros["limite"])
        elif codigo == "detener_proceso":
            datos = detener_proceso(parametros)
        else:
            datos = registros(codigo, parametros["limite"])
    except PermissionError:
        datos = {"error": "permiso_sistema_denegado"}
    print("HERMES_ACCION=" + codigo)
    print(json.dumps(datos, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    principal()
