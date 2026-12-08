"""Cliente JSON de la API de Hermes para terminales y agentes."""

import json
import os
import stat
from base64 import b64encode
from pathlib import Path
from urllib.parse import unquote, urlsplit

import aiohttp
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator


class ErrorClienteHermes(Exception):
    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(mensaje)
        self.codigo = codigo


class ConfiguracionCliente(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = "http://127.0.0.1:8000"
    usuario: str = Field(min_length=1, max_length=100)
    contrasena: SecretStr = Field(min_length=1)
    tiempo_limite_segundos: int = Field(default=120, ge=1, le=3600)

    @field_validator("url")
    @classmethod
    def validar_url(cls, valor: str) -> str:
        partes = urlsplit(valor)
        if (
            partes.scheme not in {"http", "https"}
            or not partes.hostname
            or partes.username is not None
            or partes.password is not None
            or partes.path not in {"", "/"}
            or partes.query
            or partes.fragment
        ):
            raise ValueError("URL de API no válida")
        if partes.scheme == "http" and partes.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("La API remota requiere HTTPS")
        return valor.rstrip("/")


def cargar_cliente(ruta: Path) -> ConfiguracionCliente:
    try:
        descriptor = os.open(ruta, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(descriptor, "rb") as archivo:
            metadatos = os.fstat(archivo.fileno())
            if not stat.S_ISREG(metadatos.st_mode) or metadatos.st_mode & 0o077:
                raise ValueError("archivo no privado")
            contenido = archivo.read(65_537)
            if len(contenido) > 65_536:
                raise ValueError("archivo demasiado grande")
            return ConfiguracionCliente.model_validate_json(contenido)
    except (OSError, ValueError, ValidationError):
        raise ErrorClienteHermes(
            "configuracion_cliente_no_valida",
            "Prepara el archivo privado del cliente con el comando configurar-cliente (permisos 600).",
        ) from None


def validar_ruta_api(ruta: str) -> None:
    partes = urlsplit(ruta)
    camino = unquote(partes.path)
    if (
        partes.scheme
        or partes.netloc
        or partes.fragment
        or "\\" in camino
        or ".." in camino.split("/")
        or not (camino.startswith("/api/v1/") or camino == "/esquema_api.json")
    ):
        raise ErrorClienteHermes("ruta_no_valida", "La ruta debe pertenecer a la API de Hermes.")


async def solicitar_api(
    configuracion: ConfiguracionCliente, metodo: str, ruta: str, datos: object = None
) -> object:
    validar_ruta_api(ruta)
    try:
        credenciales = (
            f"{configuracion.usuario}:{configuracion.contrasena.get_secret_value()}".encode()
        )
        cabeceras = {"Authorization": "Basic " + b64encode(credenciales).decode("ascii")}
        async with aiohttp.ClientSession(
            headers=cabeceras,
            timeout=aiohttp.ClientTimeout(total=configuracion.tiempo_limite_segundos),
        ) as sesion:
            async with sesion.request(
                metodo, configuracion.url + ruta, json=datos, allow_redirects=False
            ) as respuesta:
                contenido = bytearray()
                async for bloque in respuesta.content.iter_chunked(65_536):
                    contenido.extend(bloque)
                    if len(contenido) > 4_000_000:
                        raise ErrorClienteHermes(
                            "respuesta_demasiado_grande",
                            "La respuesta supera 4 MB. Reduce el límite de consulta.",
                        )
                if respuesta.status >= 400:
                    # Solo los campos normalizados del backend; no refleja HTML ni validaciones con entradas secretas.
                    try:
                        error = json.loads(contenido)
                        codigo = error.get("codigo", "error_api")
                        mensaje = error.get("mensaje", "La API rechazó la operación.")
                    except (ValueError, AttributeError):
                        codigo, mensaje = "error_api", "La API rechazó la operación."
                    raise ErrorClienteHermes(str(codigo)[:100], str(mensaje)[:500])
                if 300 <= respuesta.status < 400:
                    raise ErrorClienteHermes(
                        "redireccion_rechazada", "La API respondió con una redirección."
                    )
                return json.loads(contenido) if contenido else None
    except (aiohttp.ClientError, TimeoutError, ValueError):
        raise ErrorClienteHermes(
            "api_no_disponible", "No fue posible obtener una respuesta JSON de Hermes."
        ) from None
