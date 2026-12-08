"""Comandos y presentación comunes de las operaciones ampliadas."""

from aplicacion.acciones.registro import obtener_definicion_accion
from aplicacion.esquemas.acciones import SolicitudEjecucionAccion
from aplicacion.esquemas.monitoreo import ConfigurarMonitoreoServidor


def interpretar_umbrales(argumentos: list[str]) -> ConfigurarMonitoreoServidor:
    if len(argumentos) < 3:
        raise ValueError("Indica los umbrales de CPU, RAM y disco.")
    return ConfigurarMonitoreoServidor(
        umbral_cpu=float(argumentos[0]),
        umbral_memoria=float(argumentos[1]),
        umbral_disco=float(argumentos[2]),
        servicios_criticos=argumentos[3:],
    )


def formatear_monitoreo(registros: list[dict[str, object]], configuraciones: bool) -> str:
    if not registros:
        return (
            "No hay políticas de monitoreo."
            if configuraciones
            else "No hay alertas para ese filtro."
        )
    if configuraciones:
        return "Políticas (hasta 50):\n" + "\n".join(
            f"Servidor {r['id_servidor']} · activo: {r['activo']} · CPU {r['umbral_cpu']} %, "
            f"RAM {r['umbral_memoria']} %, disco {r['umbral_disco']} % · "
            f"servicios: {', '.join(r['nombres_servicios_criticos']) or 'ninguno'}"
            for r in registros
        )
    return "Alertas recientes (hasta 50):\n" + "\n".join(
        f"#{r['id_alerta']} · {r['nombre_servidor']} · {r['estado']} · {r['mensaje_apertura']}"
        for r in registros
    )


COMANDOS_OPERACION = {
    "capacidad": ("obtener_capacidad", ""),
    "procesos": ("listar_procesos", "[limite]"),
    "detener_proceso": ("detener_proceso", "<pid> <identidad_inicio> [forzar]"),
    "puertos": ("consultar_red", "[limite]"),
    "servicios_fallidos": ("listar_servicios_fallidos", "[limite]"),
    "eventos": ("consultar_eventos", "[limite]"),
}


def interpretar_operacion_chat(
    comando: str, argumentos: list[str]
) -> tuple[str, SolicitudEjecucionAccion, bool]:
    codigo, _ = COMANDOS_OPERACION[comando]
    parametros: dict[str, object] = {}
    if comando == "detener_proceso":
        if len(argumentos) not in (2, 3) or (len(argumentos) == 3 and argumentos[2] != "forzar"):
            raise ValueError("argumentos incorrectos")
        parametros = {
            "id_proceso": int(argumentos[0]),
            "identidad_inicio": argumentos[1],
            "forzar": len(argumentos) == 3,
        }
    elif comando == "capacidad":
        if argumentos:
            raise ValueError("no admite argumentos")
    elif argumentos:
        if len(argumentos) != 1:
            raise ValueError("indica solo el límite")
        parametros = {"limite": int(argumentos[0])}
    definicion = obtener_definicion_accion(codigo)
    parametros = definicion.validar_parametros(parametros).model_dump()
    return codigo, SolicitudEjecucionAccion(parametros=parametros), definicion.requiere_confirmacion


def formatear_bytes(valor: object) -> str:
    if not isinstance(valor, (float, int)):
        return "no disponible"
    for unidad in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(valor) < 1024 or unidad == "PiB":
            return f"{valor:.2f} {unidad}"
        valor /= 1024
    return "no disponible"


def formatear_operacion(codigo: str, datos: dict[str, object]) -> str:
    if codigo == "obtener_capacidad":
        lineas = [
            f"CPU: {datos['cpu_logicas']} procesadores lógicos · {datos['cpu_modelo']}",
            f"Arquitectura: {datos['arquitectura']}",
            f"RAM total: {formatear_bytes(datos['memoria_total_bytes'])}",
            f"RAM disponible: {formatear_bytes(datos['memoria_disponible_bytes'])}",
            f"Swap/paginación total: {formatear_bytes(datos.get('swap_total_bytes'))}",
            "Volúmenes (capacidad utilizable; no sumar discos y volúmenes):",
        ]
        for volumen in datos["volumenes"]:
            lineas.append(
                f"{volumen['montaje']}: total {formatear_bytes(volumen['total_bytes'])}, "
                f"usado {formatear_bytes(volumen['usado_bytes'])}, "
                f"disponible {formatear_bytes(volumen['disponible_bytes'])}"
            )
        if datos.get("discos_fisicos"):
            lineas.append("Discos presentados al sistema:")
            lineas.extend(
                f"{d['nombre']}: {formatear_bytes(d['total_bytes'])}"
                for d in datos["discos_fisicos"]
            )
    elif codigo == "listar_procesos":
        lineas = [
            f"Procesos: mostrando {len(datos['procesos'])} de {datos['total']} (por RAM).",
            "CPU acumulada en segundos; no representa porcentaje instantáneo.",
        ]
        for proceso in datos["procesos"]:
            lineas.append(
                f"PID {proceso['id_proceso']} · {proceso['nombre']} · "
                f"RAM {formatear_bytes(proceso['memoria_bytes'])} · CPU {proceso['cpu_segundos']:.2f} s\n"
                f"Inicio: {proceso['identidad_inicio'] or 'no disponible'}"
            )
    elif codigo == "detener_proceso":
        lineas = [f"Proceso {datos['id_proceso']}: {datos['estado']}; forzado: {datos['forzado']}."]
    else:
        lineas = [f"Fuente: {datos['fuente']}", *datos["registros"]]
        if not datos["registros"]:
            lineas.append("Sin resultados en esta consulta.")
    return "\n".join(lineas)


def dividir_texto(texto: str, limite: int) -> list[str]:
    return [texto[inicio : inicio + limite] for inicio in range(0, len(texto), limite)] or [""]


def resumir_operacion(codigo: str, datos: dict[str, object]) -> str:
    if codigo == "obtener_capacidad":
        return (
            f"CPU {datos['cpu_logicas']} · RAM {formatear_bytes(datos['memoria_total_bytes'])} "
            f"(disponible {formatear_bytes(datos['memoria_disponible_bytes'])}) · "
            + "; ".join(
                f"{v['montaje']}: {formatear_bytes(v['total_bytes'])}"
                for v in datos["volumenes"][:3]
            )
        )
    if codigo == "listar_procesos":
        return f"{datos['total']} procesos; {len(datos['procesos'])} devueltos"
    if codigo == "detener_proceso":
        return f"PID {datos['id_proceso']}: {datos['estado']}"
    return f"{len(datos['registros'])} registros de {datos['fuente']}"
