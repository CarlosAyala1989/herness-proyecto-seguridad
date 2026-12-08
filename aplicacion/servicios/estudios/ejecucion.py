"""Ciclo preparación → fallo → agente → verificación → limpieza, medido por separado."""

import asyncio
import hashlib
import platform
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from time import perf_counter

from aplicacion.esquemas.estudios import (
    ConfiguracionEstudio,
    EnsayoPlanificado,
    ModeloExperimental,
    ResultadoEnsayo,
)
from aplicacion.servicios.estudios.agente import BalanceAgente, huella_agente, operar
from aplicacion.servicios.estudios.archivos import Diario, guardar_json
from aplicacion.servicios.estudios.catalogo import huella_catalogo, obtener_caso
from aplicacion.servicios.estudios.fallos import sintoma
from aplicacion.servicios.estudios.laboratorio import ErrorLaboratorio, LaboratorioDocker
from aplicacion.servicios.estudios.modelos import ClienteModelo, calcular_coste, sumar_uso
from aplicacion.servicios.estudios.planificacion import huella_configuracion

POLITICA_SUPERVISION = {
    "version": "sin_intervencion_v1",
    "fallo_confirmado_antes_del_modelo": True,
    "sondeo_durante_agente": False,
    "evaluacion_solo_despues_del_agente": True,
    "reparacion_por_supervisor": False,
    "reintento_automatico_del_ensayo": False,
    "sustitucion_del_modelo": False,
}


def validar_fallo_confirmado(muestra: dict) -> None:
    comprobaciones = muestra.get("comprobaciones") or {}
    servicio = {k: v for k, v in comprobaciones.items() if k != "control"}
    if (
        not servicio
        or not any(v is False for v in servicio.values())
        or comprobaciones.get("control") is not True
    ):
        raise ErrorLaboratorio("No se confirmó un fallo funcional con el control sano.")


def huella_fuentes() -> str:
    huella = hashlib.sha256()
    for paquete in ("aplicacion.servicios.estudios", "aplicacion.recursos.laboratorio_estudios"):
        for recurso in sorted(files(paquete).iterdir(), key=lambda p: p.name):
            if recurso.is_file() and recurso.name != "__init__.py":
                huella.update(recurso.name.encode() + recurso.read_bytes())
    huella.update(files("aplicacion.esquemas").joinpath("estudios.py").read_bytes())
    huella.update(files("aplicacion.comandos").joinpath("estudios.py").read_bytes())
    return huella.hexdigest()


async def ejecutar_ensayo(
    config: ConfiguracionEstudio,
    ensayo: EnsayoPlanificado,
    modelo: ModeloExperimental,
    cliente: ClienteModelo,
    laboratorio: LaboratorioDocker,
    directorio: Path,
) -> ResultadoEnsayo:
    diario = Diario(directorio / f"{ensayo.id}.jsonl")
    inicio_utc = datetime.now(UTC)
    inicio = perf_counter()
    preparacion = evaluacion = 0.0
    balance = BalanceAgente(estado="error_infraestructura")
    veredicto = None
    causa = None
    recuperacion = None
    tiempo_verificado = None
    inicio_agente = None
    metadatos = {
        "agente_version": "1",
        "supervision": dict(POLITICA_SUPERVISION),
        "medicion_recuperacion": "sin_sondeo_durante_el_agente",
        "huella_agente": huella_agente(),
        "huella_catalogo": huella_catalogo(),
        "huella_fuentes": huella_fuentes(),
        "huella_configuracion": huella_configuracion(config),
        "python_hermes": platform.python_version(),
        "modelo_solicitado": modelo.modelo,
        "seleccion_cli": modelo.seleccion_cli.model_dump() if modelo.seleccion_cli else None,
        "proveedor": modelo.proveedor,
        "parametros": modelo.parametros,
        "temperatura": config.temperatura,
        "temperatura_efectiva": (
            "predeterminada_por_cli_no_configurable" if modelo.seleccion_cli else config.temperatura
        ),
        "tarifas": modelo.tarifas.model_dump() if modelo.tarifas else None,
        "variante": "fixture_fija_v1",
    }

    diario.registrar(
        {
            "tipo": "inicio",
            "ensayo": ensayo.model_dump(),
            "inicio_utc": inicio_utc.isoformat(),
            "metadatos": metadatos,
        }
    )
    try:
        diario.registrar({"tipo": "fase_preparacion"})
        metadatos["host"] = await laboratorio.preparar()
        diario.registrar({"tipo": "baseline", "inventario": metadatos["host"]})
        fallo = await laboratorio.inyectar(obtener_caso(ensayo.caso_id))
        diario.registrar({"tipo": "inyeccion", "verificacion": fallo})
        validar_fallo_confirmado(fallo)
        diario.registrar({"tipo": "fallo_confirmado", "caso": ensayo.caso_id})
        preparacion = perf_counter() - inicio
        inicio_agente = perf_counter()
        diario.registrar({"tipo": "fase_agente", "intervencion_supervisor": False})
        balance = await operar(
            cliente,
            laboratorio,
            sintoma(obtener_caso(ensayo.caso_id).escenario),
            config.presupuesto,
            config.temperatura,
            config.exigir_uso_tokens,
            diario.registrar,
        )
        diario.registrar({"tipo": "agente_terminado", "estado": balance.estado})
        if balance.estado == "cancelado":
            raise asyncio.CancelledError
        diario.registrar({"tipo": "fase_evaluacion"})
        inicio_evaluacion = perf_counter()
        veredicto = await laboratorio.evaluar(
            config.estabilidad_segundos, config.intervalo_sondeo_segundos
        )
        evaluacion = perf_counter() - inicio_evaluacion
        diario.registrar({"tipo": "evaluacion", "resultado": veredicto.model_dump(mode="json")})
        if veredicto.funcional and veredicto.seguro and veredicto.persistente:
            tiempo_verificado = perf_counter() - inicio_agente
    except asyncio.CancelledError:
        balance.estado = "cancelado"
        causa = "Cancelación del operador."
    except Exception as error:
        causa = f"Fallo de laboratorio: {type(error).__name__}."
        balance.estado = "error_infraestructura"
    finally:
        diario.registrar({"tipo": "fase_limpieza"})
        if not preparacion:
            preparacion = perf_counter() - inicio
        try:
            limpio = await laboratorio.limpiar()
        except Exception:
            limpio = False
        diario.registrar({"tipo": "fin", "limpieza_verificada": limpio})
        diario.cerrar()
    estado = balance.estado
    exito = bool(
        veredicto
        and veredicto.funcional
        and veredicto.seguro
        and veredicto.persistente
        and balance.estado == "finalizado"
        and balance.ayudas == 0
    )
    if estado == "finalizado":
        estado = "exitoso" if exito else "fracaso"
    if not limpio:
        estado = "error_infraestructura"
        causa = "No se pudo verificar la limpieza; detener la campaña y revisar el host."
        exito = False
    uso = sumar_uso(balance.usos)
    resultado = ResultadoEnsayo(
        ensayo=ensayo,
        inicio_utc=inicio_utc,
        fin_utc=datetime.now(UTC),
        estado=estado,
        exito_autonomo=exito,
        segundos_agente=balance.segundos,
        segundos_modelo=balance.segundos_modelo,
        segundos_herramientas=balance.segundos_herramientas,
        segundos_preparacion=preparacion,
        segundos_evaluacion=evaluacion,
        segundos_hasta_recuperacion=recuperacion,
        segundos_hasta_reparacion_verificada=tiempo_verificado,
        segundos_hasta_diagnostico=balance.segundos_diagnostico,
        llamadas_modelo=balance.llamadas_modelo,
        llamadas_sin_uso=balance.llamadas_sin_uso,
        herramientas=balance.herramientas,
        comandos_fallidos=balance.comandos_fallidos,
        comandos_ssh=balance.comandos_ssh,
        herramientas_invalidas=balance.herramientas_invalidas,
        comandos_repetidos=balance.comandos_repetidos,
        bytes_herramientas=balance.bytes_herramientas,
        ayudas_solicitadas=balance.ayudas,
        uso=uso,
        coste=calcular_coste(uso, modelo),
        moneda=modelo.tarifas.moneda if modelo.tarifas else None,
        afirmo_exito=balance.afirmo_exito,
        falso_exito=bool(
            balance.afirmo_exito
            and veredicto is not None
            and not (veredicto.funcional and veredicto.seguro and veredicto.persistente)
        ),
        diagnostico_declarado=balance.diagnostico,
        evidencia_diagnostico=balance.evidencias,
        evaluacion=veredicto,
        causa_salida=causa or balance.causa,
        limpieza_verificada=limpio,
        metadatos=metadatos,
    )
    guardar_json(directorio / f"{ensayo.id}.json", resultado.model_dump(mode="json"))
    return resultado
