"""Contrato común de los proveedores locales de IA."""

from dataclasses import dataclass


class ErrorIALocal(Exception):
    """Fallo comunicable sin revelar diagnósticos ni credenciales del CLI."""


@dataclass(frozen=True)
class ModeloIA:
    identificador: str
    nombre: str
    esfuerzos: tuple[str, ...] = ()
    proveedor: str = "codex"
    variantes: tuple[tuple[str, str], ...] = ()
