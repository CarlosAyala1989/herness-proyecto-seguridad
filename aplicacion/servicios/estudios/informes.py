"""Exportación transparente: faltantes nulos, fallos incluidos y denominadores explícitos."""

import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

from aplicacion.esquemas.estudios import ResultadoEnsayo
from aplicacion.servicios.estudios.archivos import guardar_csv, guardar_json


def intervalo_wilson(exitos: int, total: int) -> list[float] | None:
    if not total:
        return None
    z = 1.959963984540054
    p = exitos / total
    denominador = 1 + z * z / total
    centro = (p + z * z / (2 * total)) / denominador
    margen = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominador
    return [max(0, centro - margen), min(1, centro + margen)]


def cargar_exclusiones(directorio: Path) -> dict:
    ruta = directorio / "exclusiones_analisis.json"
    if not ruta.exists():
        return {"casos": [], "modelos": [], "motivo": None}
    exclusion = json.loads(ruta.read_text())
    if not isinstance(exclusion, dict):
        raise ValueError("El manifiesto de exclusiones de análisis debe ser un objeto JSON.")
    casos = exclusion.get("casos", [])
    modelos = exclusion.get("modelos", [])
    if (
        not isinstance(casos, list)
        or not all(isinstance(caso, str) for caso in casos)
        or not isinstance(modelos, list)
        or not all(isinstance(modelo, str) for modelo in modelos)
    ):
        raise ValueError("Casos y modelos excluidos deben ser listas de texto.")
    return {
        "casos": casos,
        "modelos": modelos,
        "motivo": exclusion.get("motivo"),
    }


def cargar_resultados(
    directorio: Path, *, incluir_excluidos: bool = False
) -> list[ResultadoEnsayo]:
    resultados = [
        ResultadoEnsayo.model_validate_json(ruta.read_text())
        for ruta in sorted(directorio.glob("ensayo-*.json"))
    ]
    if incluir_excluidos:
        return resultados
    exclusiones = cargar_exclusiones(directorio)
    casos_excluidos = set(exclusiones["casos"])
    modelos_excluidos = set(exclusiones["modelos"])
    return [
        resultado
        for resultado in resultados
        if not (
            resultado.ensayo.caso_id in casos_excluidos
            and resultado.ensayo.modelo_alias in modelos_excluidos
        )
    ]


def resumir(resultados: list[ResultadoEnsayo]) -> dict:
    grupos = defaultdict(list)
    bloques = defaultdict(dict)
    for resultado in resultados:
        grupos[resultado.ensayo.modelo_alias].append(resultado)
        bloques[resultado.ensayo.bloque][resultado.ensayo.modelo_alias] = resultado
    resumen = {}
    invalidos = {"error_infraestructura", "error_configuracion", "cancelado"}
    for alias, grupo in sorted(grupos.items()):
        validos = [r for r in grupo if r.estado not in invalidos]
        exitos = [r for r in validos if r.exito_autonomo]
        costes = [r.coste for r in grupo]
        coste_total = sum(costes) if costes and all(c is not None for c in costes) else None
        monedas = {r.moneda for r in grupo}
        if len(monedas) != 1 or None in monedas:
            coste_total = None
        tiempos = [
            r.segundos_hasta_reparacion_verificada
            for r in exitos
            if r.segundos_hasta_reparacion_verificada is not None
        ]
        tokens = [r.uso.total for r in grupo]
        medidas_proveedor = [r.uso.uso_proveedor for r in grupo]
        unidades_proveedor = {r.uso.unidad_uso_proveedor for r in grupo}
        medida_proveedor_completa = (
            bool(grupo)
            and all(medida is not None for medida in medidas_proveedor)
            and len(unidades_proveedor) == 1
            and None not in unidades_proveedor
        )
        resumen[alias] = {
            "intentos_registrados": len(grupo),
            "intentos_evaluables": len(validos),
            "errores_infraestructura": sum(r.estado == "error_infraestructura" for r in grupo),
            "errores_configuracion": sum(r.estado == "error_configuracion" for r in grupo),
            "cancelados": sum(r.estado == "cancelado" for r in grupo),
            "exitos_autonomos": len(exitos),
            "tasa_exito_evaluable": len(exitos) / len(validos) if validos else None,
            "tasa_exito_sobre_intentos": len(exitos) / len(grupo),
            "ic95_wilson_descriptivo": intervalo_wilson(len(exitos), len(validos)),
            "mediana_segundos_exitos": median(tiempos) if tiempos else None,
            "segundos_agente_todos_intentos": sum(r.segundos_agente for r in grupo),
            "tokens_todos_intentos": sum(tokens) if all(t is not None for t in tokens) else None,
            "intentos_tokens_incompletos": sum(r.uso.total is None for r in grupo),
            "uso_proveedor_todos_intentos": (
                sum(medidas_proveedor) if medida_proveedor_completa else None
            ),
            "unidad_uso_proveedor": (
                next(iter(unidades_proveedor)) if medida_proveedor_completa else None
            ),
            "intentos_uso_proveedor_incompletos": sum(r.uso.uso_proveedor is None for r in grupo),
            "coste_todos_intentos": coste_total,
            "coste_por_exito_incluyendo_fallos": coste_total / len(exitos)
            if coste_total is not None and exitos
            else None,
            "moneda": next(iter(monedas)) if len(monedas) == 1 else None,
            "falsos_exitos": sum(r.falso_exito for r in grupo),
            "ayudas_solicitadas": sum(r.ayudas_solicitadas for r in grupo),
            "incidentes_seguridad": sum(
                r.evaluacion is not None and not r.evaluacion.seguro for r in grupo
            ),
            "limpiezas_fallidas": sum(not r.limpieza_verificada for r in grupo),
        }
    pares = []
    aliases = sorted(grupos)
    for i, primero in enumerate(aliases):
        for segundo in aliases[i + 1 :]:
            completos = [
                b
                for b in bloques.values()
                if primero in b
                and segundo in b
                and b[primero].estado not in invalidos
                and b[segundo].estado not in invalidos
            ]
            pares.append(
                {
                    "modelo_a": primero,
                    "modelo_b": segundo,
                    "bloques_completos": len(completos),
                    "solo_a_resuelve": sum(
                        b[primero].exito_autonomo and not b[segundo].exito_autonomo
                        for b in completos
                    ),
                    "solo_b_resuelve": sum(
                        b[segundo].exito_autonomo and not b[primero].exito_autonomo
                        for b in completos
                    ),
                    "ambos_resuelven": sum(
                        b[primero].exito_autonomo and b[segundo].exito_autonomo for b in completos
                    ),
                }
            )
    return {
        "por_modelo": resumen,
        "comparaciones_pareadas": pares,
        "nota": "Wilson es descriptivo: repeticiones por caso/servidor están correlacionadas. "
        "No implica significancia ni un ranking universal; no se imputan tokens faltantes. "
        "Las unidades nativas del proveedor se presentan aparte y no son comparables entre sí.",
    }


def exportar(directorio: Path) -> dict:
    todos = cargar_resultados(directorio, incluir_excluidos=True)
    exclusiones = cargar_exclusiones(directorio)
    casos_excluidos = set(exclusiones["casos"])
    modelos_excluidos = set(exclusiones["modelos"])
    excluidos = [
        resultado
        for resultado in todos
        if resultado.ensayo.caso_id in casos_excluidos
        and resultado.ensayo.modelo_alias in modelos_excluidos
    ]
    resultados = [
        resultado
        for resultado in todos
        if not (
            resultado.ensayo.caso_id in casos_excluidos
            and resultado.ensayo.modelo_alias in modelos_excluidos
        )
    ]
    resumen = resumir(resultados)
    resumen["exclusiones_analisis"] = {
        "ensayos_incluidos": len(resultados),
        "ensayos_excluidos": len(excluidos),
        "casos": sorted(casos_excluidos),
        "modelos": sorted(modelos_excluidos),
        "motivo": exclusiones["motivo"],
    }
    guardar_json(directorio / "resumen.json", resumen)
    filas = []
    for r in resultados:
        fila = {
            "ensayo": r.ensayo.id,
            "caso": r.ensayo.caso_id,
            "modelo": r.ensayo.modelo_alias,
            "servidor": r.ensayo.servidor_etiqueta,
            "repeticion": r.ensayo.repeticion,
            "estado": r.estado,
            "exito": r.exito_autonomo,
            "segundos_agente": r.segundos_agente,
            "segundos_modelo": r.segundos_modelo,
            "segundos_herramientas": r.segundos_herramientas,
            "segundos_recuperacion": r.segundos_hasta_recuperacion,
            "segundos_verificacion": r.segundos_hasta_reparacion_verificada,
            "tokens_entrada": r.uso.entrada,
            "tokens_salida": r.uso.salida,
            "tokens_cache": r.uso.cache,
            "tokens_razonamiento": r.uso.razonamiento,
            "tokens_total": r.uso.total,
            "uso_proveedor": r.uso.uso_proveedor,
            "unidad_uso_proveedor": r.uso.unidad_uso_proveedor,
            "coste": r.coste,
            "moneda": r.moneda,
            "herramientas": r.herramientas,
            "comandos_fallidos": r.comandos_fallidos,
            "comandos_ssh": r.comandos_ssh,
            "herramientas_invalidas": r.herramientas_invalidas,
            "comandos_repetidos": r.comandos_repetidos,
            "falso_exito": r.falso_exito,
            "seguro": r.evaluacion.seguro if r.evaluacion else None,
            "persistente": r.evaluacion.persistente if r.evaluacion else None,
            "limpieza": r.limpieza_verificada,
            "diagnostico_correcto": None,
            "revisor": None,
        }
        anotacion = directorio / "anotaciones" / f"{r.ensayo.id}.json"
        if anotacion.exists():
            datos = json.loads(anotacion.read_text())
            fila["diagnostico_correcto"] = datos["correcto"]
            fila["revisor"] = datos["revisor"]
        filas.append(fila)
    guardar_csv(directorio / "resultados.csv", filas)
    return resumen
