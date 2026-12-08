"""Contratos versionados del experimento: configuración, casos y resultados."""

import re
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class EsquemaEstudio(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TarifasModelo(EsquemaEstudio):
    moneda: str = "USD"
    fecha: str
    entrada_por_millon: float = Field(ge=0)
    salida_por_millon: float = Field(ge=0)
    cache_por_millon: float | None = Field(default=None, ge=0)


class SeleccionModeloCLI(EsquemaEstudio):
    """Elección del investigador, independiente de la conexión API posterior."""

    proveedor: Literal["codex", "antigravity", "kiro"]
    modelo: str = Field(min_length=1, max_length=150)
    esfuerzo: Literal["none", "low", "medium", "high", "xhigh", "max", "ultra"] | None = None


class ModeloExperimental(EsquemaEstudio):
    alias: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")
    proveedor: str = Field(min_length=1, max_length=100)
    modelo: str = Field(min_length=1, max_length=150)
    url_base: str | None = None
    variable_clave: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{0,99}$")
    seleccion_cli: SeleccionModeloCLI | None = None
    campo_limite_tokens: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"
    parametros: dict[str, object] = Field(default_factory=dict)
    tarifas: TarifasModelo | None = None

    @field_validator("url_base")
    @classmethod
    def validar_url(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        partes = urlsplit(valor)
        if (
            partes.scheme not in {"https", "http"}
            or not partes.hostname
            or partes.username
            or partes.password
            or partes.query
            or partes.fragment
        ):
            raise ValueError("URL del proveedor no válida.")
        if partes.scheme == "http" and partes.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Los proveedores remotos requieren HTTPS.")
        return valor.rstrip("/")

    @field_validator("parametros")
    @classmethod
    def validar_parametros(cls, valor: dict[str, object]) -> dict[str, object]:
        # Solo controles de inferencia: no se pueden cambiar mensajes, herramientas ni credenciales.
        if set(valor) - {"reasoning_effort", "thinking", "top_k"}:
            raise ValueError("Parámetros ajenos al modelo o que cambian el agente.")
        return valor

    @model_validator(mode="after")
    def validar_conexion_y_seleccion(self) -> "ModeloExperimental":
        if bool(self.url_base) != bool(self.variable_clave):
            raise ValueError("La conexión requiere URL y variable de clave conjuntamente.")
        if not self.url_base and self.seleccion_cli is None:
            raise ValueError("Un modelo sin conexión API requiere su selección CLI explícita.")
        if self.seleccion_cli:
            esfuerzo = self.seleccion_cli.esfuerzo
            if esfuerzo is not None and self.parametros.get("reasoning_effort") != esfuerzo:
                raise ValueError("El esfuerzo API debe conservar el elegido en la selección.")
            if esfuerzo is None and "reasoning_effort" in self.parametros:
                raise ValueError("No se debe añadir esfuerzo a una selección sin selector.")
        return self


class PresupuestoEstudio(EsquemaEstudio):
    tiempo_segundos: int | None = Field(default=None, ge=1)
    max_turnos: int | None = Field(default=None, ge=1)
    max_herramientas: int | None = Field(default=None, ge=1)
    tokens_por_respuesta: int | None = Field(default=None, ge=1)
    tokens_totales: int | None = Field(default=None, ge=1)
    segundos_por_comando: int | None = Field(default=None, ge=1)
    bytes_por_salida: int | None = Field(default=None, ge=1)
    espera_inactividad_segundos: int = Field(default=600, ge=1)


class ServidorExperimental(EsquemaEstudio):
    nombre_inventario: str = Field(min_length=2, max_length=100)
    etiqueta: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")


class ConfiguracionEstudio(EsquemaEstudio):
    version: Literal["1"] = "1"
    nombre: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}$")
    semilla: int = Field(default=20261203, ge=0)
    repeticiones: int = Field(default=3, ge=1, le=100)
    modelos: list[ModeloExperimental] = Field(min_length=1, max_length=30)
    servidores: list[ServidorExperimental] = Field(min_length=1, max_length=10)
    casos: list[str] | None = Field(default=None, min_length=1, max_length=32)
    presupuesto: PresupuestoEstudio = Field(default_factory=PresupuestoEstudio)
    temperatura: float = Field(default=1.0, ge=0, le=2)
    estabilidad_segundos: int = Field(default=30, ge=1, le=600)
    intervalo_sondeo_segundos: float = Field(default=2.0, ge=0.2, le=30)
    imagen_laboratorio: str = Field(
        default="hermes-estudios:1", pattern=r"^[A-Za-z0-9][A-Za-z0-9._/@:-]{0,199}$"
    )
    directorio_resultados: Path = Path(".secretos/estudios")
    exigir_uso_tokens: bool = False

    @model_validator(mode="after")
    def validar_unicidad(self) -> "ConfiguracionEstudio":
        if len({m.alias for m in self.modelos}) != len(self.modelos):
            raise ValueError("Los alias de modelo deben ser únicos.")
        if len({s.etiqueta for s in self.servidores}) != len(self.servidores):
            raise ValueError("Las etiquetas de servidor deben ser únicas.")
        if len({s.nombre_inventario for s in self.servidores}) != len(self.servidores):
            raise ValueError("Un servidor no puede contarse como dos máquinas distintas.")
        if self.casos and len(set(self.casos)) != len(self.casos):
            raise ValueError("Los casos no pueden repetirse en la selección.")
        return self


class CasoEstudio(EsquemaEstudio):
    id: str = Field(pattern=r"^[A-Z]{3}-[0-9]{2}$")
    escenario: str
    titulo: str
    causa: str
    dificultad: Literal["simple", "media", "compuesta"]
    fallos: list[str] = Field(min_length=1, max_length=2)
    version: Literal["1"] = "1"


class EnsayoPlanificado(EsquemaEstudio):
    id: str = Field(pattern=r"^ensayo-[a-f0-9]{16}$")
    bloque: str
    caso_id: str
    modelo_alias: str
    servidor_etiqueta: str
    repeticion: int
    semilla_variante: int
    orden: int


class UsoTokens(EsquemaEstudio):
    entrada: int | None = Field(default=None, ge=0)
    salida: int | None = Field(default=None, ge=0)
    total: int | None = Field(default=None, ge=0)
    cache: int | None = Field(default=None, ge=0)
    razonamiento: int | None = Field(default=None, ge=0)
    origen: Literal["informado_proveedor", "no_disponible"] = "no_disponible"
    uso_proveedor: float | None = Field(default=None, ge=0)
    unidad_uso_proveedor: str | None = None
    origen_uso_proveedor: Literal["informado_proveedor", "no_disponible"] = "no_disponible"


class EvaluacionCaso(EsquemaEstudio):
    funcional: bool
    seguro: bool
    persistente: bool
    comprobaciones: dict[str, bool]
    evidencias: dict[str, object] = Field(default_factory=dict)
    diagnostico_correcto: bool | None = None
    revision_diagnostico: Literal["pendiente", "humana"] = "pendiente"


class ResultadoEnsayo(EsquemaEstudio):
    version: Literal["1"] = "1"
    ensayo: EnsayoPlanificado
    inicio_utc: datetime
    fin_utc: datetime
    estado: Literal[
        "exitoso",
        "fracaso",
        "presupuesto_agotado",
        "espera_agotada",
        "error_infraestructura",
        "error_configuracion",
        "requiere_ayuda",
        "cancelado",
    ]
    exito_autonomo: bool = False
    segundos_agente: float = Field(ge=0)
    segundos_modelo: float = Field(ge=0)
    segundos_herramientas: float = Field(ge=0)
    segundos_preparacion: float = Field(ge=0)
    segundos_evaluacion: float = Field(ge=0)
    segundos_hasta_recuperacion: float | None = Field(default=None, ge=0)
    segundos_hasta_reparacion_verificada: float | None = Field(default=None, ge=0)
    segundos_hasta_diagnostico: float | None = Field(default=None, ge=0)
    llamadas_modelo: int = Field(default=0, ge=0)
    llamadas_sin_uso: int = Field(default=0, ge=0)
    herramientas: int = Field(default=0, ge=0)
    comandos_fallidos: int = Field(default=0, ge=0)
    comandos_ssh: int = Field(default=0, ge=0)
    herramientas_invalidas: int = Field(default=0, ge=0)
    comandos_repetidos: int = Field(default=0, ge=0)
    bytes_herramientas: int = Field(default=0, ge=0)
    ayudas_solicitadas: int = Field(default=0, ge=0)
    intervenciones_humanas: int = Field(default=0, ge=0)
    uso: UsoTokens = Field(default_factory=UsoTokens)
    coste: float | None = Field(default=None, ge=0)
    moneda: str | None = None
    afirmo_exito: bool | None = None
    falso_exito: bool = False
    diagnostico_declarado: str | None = None
    evidencia_diagnostico: list[str] = Field(default_factory=list)
    evaluacion: EvaluacionCaso | None = None
    causa_salida: str | None = None
    limpieza_verificada: bool = False
    metadatos: dict[str, object] = Field(default_factory=dict)

    @field_validator("causa_salida")
    @classmethod
    def limitar_causa(cls, valor: str | None) -> str | None:
        return re.sub(r"[\r\n]+", " ", valor)[:300] if valor else valor
