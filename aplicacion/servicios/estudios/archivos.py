"""Artefactos privados, escrituras atómicas y diario sincronizado por evento."""

import csv
import json
import os
import tempfile
from pathlib import Path


def preparar_directorio(ruta: Path) -> None:
    ruta.mkdir(parents=True, exist_ok=True, mode=0o700)
    ruta.chmod(0o700)


def guardar_json(ruta: Path, datos: object) -> None:
    preparar_directorio(ruta.parent)
    descriptor, temporal = tempfile.mkstemp(dir=ruta.parent, prefix=".hermes-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, ensure_ascii=False, indent=2, allow_nan=False)
            archivo.write("\n")
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta)
    finally:
        Path(temporal).unlink(missing_ok=True)


class Diario:
    def __init__(self, ruta: Path) -> None:
        preparar_directorio(ruta.parent)
        # O_EXCL: una interrupción no debe sobreescribirse ni repetir llamadas cobradas.
        descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        self.archivo = os.fdopen(descriptor, "w", encoding="utf-8")

    def registrar(self, datos: dict) -> None:
        self.archivo.write(json.dumps(datos, ensure_ascii=False, allow_nan=False) + "\n")
        self.archivo.flush()
        os.fsync(self.archivo.fileno())

    def cerrar(self) -> None:
        self.archivo.close()


def guardar_csv(ruta: Path, filas: list[dict]) -> None:
    preparar_directorio(ruta.parent)
    descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as archivo:
        if filas:
            escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
            escritor.writeheader()
            escritor.writerows(filas)
