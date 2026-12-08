"""Validación de capacidad, procesos y diagnósticos ampliados de ambas plataformas."""

import json
from http import HTTPStatus

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from aplicacion.acciones.errores import ErrorEjecucionAccion, ErrorRespuestaAccionNoValida
from aplicacion.acciones.registro import CodigoAccion
from aplicacion.errores import ErrorHermes
from aplicacion.interfaces.transporte_remoto import ResultadoEjecucionRemota

ACCIONES_OPERACION = {
    CodigoAccion.OBTENER_CAPACIDAD,
    CodigoAccion.LISTAR_PROCESOS,
    CodigoAccion.DETENER_PROCESO,
    CodigoAccion.CONSULTAR_RED,
    CodigoAccion.LISTAR_SERVICIOS_FALLIDOS,
    CodigoAccion.CONSULTAR_EVENTOS,
}


class DatosOperacion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class VolumenCapacidad(DatosOperacion):
    montaje: str = Field(min_length=1, max_length=500)
    total_bytes: int = Field(ge=0)
    usado_bytes: int = Field(ge=0)
    disponible_bytes: int = Field(ge=0)

    @model_validator(mode="after")
    def validar_espacio(self) -> "VolumenCapacidad":
        if max(self.usado_bytes, self.disponible_bytes) > self.total_bytes:
            raise ValueError("El espacio de un volumen es incoherente.")
        return self


class DiscoFisico(DatosOperacion):
    nombre: str = Field(min_length=1, max_length=200)
    total_bytes: int = Field(ge=0)


class CapacidadEquipo(DatosOperacion):
    cpu_logicas: int = Field(ge=1)
    cpu_modelo: str = Field(min_length=1, max_length=200)
    arquitectura: str = Field(min_length=1, max_length=100)
    memoria_total_bytes: int = Field(gt=0)
    memoria_disponible_bytes: int = Field(ge=0)
    swap_total_bytes: int | None = Field(default=None, ge=0)
    swap_disponible_bytes: int | None = Field(default=None, ge=0)
    volumenes: list[VolumenCapacidad] = Field(min_length=1, max_length=100)
    discos_fisicos: list[DiscoFisico] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validar_memoria(self) -> "CapacidadEquipo":
        if self.memoria_disponible_bytes > self.memoria_total_bytes:
            raise ValueError("La memoria disponible supera la total.")
        if (
            self.swap_disponible_bytes is not None
            and self.swap_total_bytes is not None
            and self.swap_disponible_bytes > self.swap_total_bytes
        ):
            raise ValueError("La swap disponible supera la total.")
        return self


class ProcesoSistema(DatosOperacion):
    id_proceso: int = Field(ge=1)
    nombre: str = Field(min_length=1, max_length=200)
    memoria_bytes: int = Field(ge=0)
    cpu_segundos: float = Field(ge=0)
    identidad_inicio: str | None = Field(default=None, max_length=100)


class ListadoProcesos(DatosOperacion):
    procesos: list[ProcesoSistema] = Field(max_length=100)
    total: int = Field(ge=0)


class RegistrosSistema(DatosOperacion):
    registros: list[str] = Field(max_length=100)
    fuente: str = Field(min_length=1, max_length=100)


class ProcesoDetenido(DatosOperacion):
    id_proceso: int = Field(ge=2)
    estado: str = Field(pattern=r"^(senal_enviada|finalizado)$")
    forzado: bool


ERRORES_OPERACION = {
    "operacion_fallida": (
        "El sistema no pudo completar la operación solicitada.",
        HTTPStatus.BAD_GATEWAY,
    ),
    "proceso_no_encontrado": ("El proceso ya no existe.", HTTPStatus.NOT_FOUND),
    "proceso_cambiado": (
        "El PID corresponde ahora a otro proceso. Vuelve a consultar /procesos.",
        HTTPStatus.CONFLICT,
    ),
    "proceso_requiere_forzado": (
        "El proceso no admite cierre gradual. Para terminarlo indica forzar explícitamente.",
        HTTPStatus.CONFLICT,
    ),
    "proceso_protegido": (
        "Hermes no permite detener un proceso crítico ni la sesión SSH actual.",
        HTTPStatus.FORBIDDEN,
    ),
    "operacion_no_disponible": (
        "Falta una herramienta o capacidad del sistema requerida para esta operación.",
        HTTPStatus.NOT_IMPLEMENTED,
    ),
    "permiso_sistema_denegado": (
        "La cuenta SSH no tiene permiso para esta operación.",
        HTTPStatus.FORBIDDEN,
    ),
}


def interpretar_operacion(
    codigo: CodigoAccion, resultado: ResultadoEjecucionRemota
) -> dict[str, object]:
    if resultado.codigo_salida != 0:
        raise ErrorEjecucionAccion(resultado.codigo_salida)
    try:
        marcador, contenido = resultado.salida.strip().split("\n", 1)
        if marcador != f"HERMES_ACCION={codigo.value}":
            raise ValueError("marcador incorrecto")
        datos = json.loads(contenido)
        if isinstance(datos, dict) and datos.get("error") in ERRORES_OPERACION:
            error = datos["error"]
            mensaje, estado = ERRORES_OPERACION[error]
            raise ErrorHermes(mensaje, codigo=error, estado_http=estado)
        modelo = (
            CapacidadEquipo
            if codigo is CodigoAccion.OBTENER_CAPACIDAD
            else ListadoProcesos
            if codigo is CodigoAccion.LISTAR_PROCESOS
            else ProcesoDetenido
            if codigo is CodigoAccion.DETENER_PROCESO
            else RegistrosSistema
        )
        return modelo.model_validate(datos).model_dump()
    except (ValueError, TypeError, ValidationError):
        raise ErrorRespuestaAccionNoValida() from None
