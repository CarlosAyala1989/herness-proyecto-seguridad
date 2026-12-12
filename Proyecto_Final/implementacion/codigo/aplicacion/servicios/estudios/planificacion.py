"""Bloques pareados y orden aleatorio reproducible, sin invocar proveedores."""

import hashlib
import json
import random
from pathlib import Path

from aplicacion.esquemas.estudios import ConfiguracionEstudio, EnsayoPlanificado
from aplicacion.servicios.estudios.catalogo import listar_casos, obtener_caso


def huella_configuracion(configuracion: ConfiguracionEstudio) -> str:
    return hashlib.sha256(configuracion.model_dump_json().encode()).hexdigest()


def resolver_caso(valor: str) -> str:
    """Un número humano conserva el orden del catálogo; el ID evita ambigüedades."""
    valor = valor.strip().upper()
    if valor.isdecimal():
        indice = int(valor) - 1
        casos = listar_casos()
        if not 0 <= indice < len(casos):
            raise ValueError("El número de caso debe estar entre 1 y 32.")
        return casos[indice].id
    return obtener_caso(valor).id


def seleccionar_pendientes(
    ensayos: list[EnsayoPlanificado],
    directorio: Path,
    caso: str | None = None,
    solo_uno: bool = False,
) -> list[EnsayoPlanificado]:
    pendientes = [
        e
        for e in ensayos
        if (caso is None or e.caso_id == caso) and not (directorio / f"{e.id}.json").exists()
    ]
    return pendientes[:1] if solo_uno else pendientes


def planificar(configuracion: ConfiguracionEstudio) -> list[EnsayoPlanificado]:
    casos = configuracion.casos or [caso.id for caso in listar_casos()]
    for caso in casos:
        obtener_caso(caso)
    bloques = [
        (caso, servidor.etiqueta, repeticion)
        for caso in casos
        for servidor in configuracion.servidores
        for repeticion in range(1, configuracion.repeticiones + 1)
    ]
    generador = random.Random(configuracion.semilla)  # noqa: S311
    generador.shuffle(bloques)
    ensayos = []
    for caso, servidor, repeticion in bloques:
        bloque = f"{caso}/{servidor}/{repeticion}"
        variante = int(
            hashlib.sha256(f"{configuracion.semilla}/{bloque}".encode()).hexdigest()[:8], 16
        )
        modelos = list(configuracion.modelos)
        generador.shuffle(modelos)
        for modelo in modelos:
            identificador = hashlib.sha256(
                json.dumps([huella_configuracion(configuracion), bloque, modelo.alias]).encode()
            ).hexdigest()[:16]
            ensayos.append(
                EnsayoPlanificado(
                    id=f"ensayo-{identificador}",
                    bloque=bloque,
                    caso_id=caso,
                    modelo_alias=modelo.alias,
                    servidor_etiqueta=servidor,
                    repeticion=repeticion,
                    semilla_variante=variante,
                    orden=len(ensayos) + 1,
                )
            )
    return ensayos
