"""Operación local de una cola experimental en segundo plano."""

import argparse
import json
from pathlib import Path

from aplicacion.servicios.campana_estudios import (
    activo,
    actualizar,
    consultar_estado,
    iniciar,
    trabajar,
)


def principal() -> None:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("accion", choices=("iniciar", "estado", "detener", "trabajador"))
    analizador.add_argument(
        "--cola", type=Path, default=Path(".secretos/estudios/cola_local/cola.json")
    )
    analizador.add_argument("--bloqueo-fd", type=int, help=argparse.SUPPRESS)
    alcance = analizador.add_mutually_exclusive_group()
    alcance.add_argument("--caso", help="Ejecutar o consultar solo este número (4–32) o ID.")
    alcance.add_argument(
        "--todos", action="store_true", help="Todos los casos de la cola, en serie."
    )
    args = analizador.parse_args()
    ruta = args.cola.resolve()
    directorio = ruta.parent
    try:
        if args.accion == "trabajador":
            if args.bloqueo_fd is None:
                raise ValueError("El trabajador debe iniciarse mediante iniciar.")
            raise SystemExit(trabajar(ruta, directorio, args.bloqueo_fd, args.caso))
        if args.accion == "iniciar":
            respuesta = iniciar(ruta, directorio, args.caso)
        else:
            if args.accion == "detener" and (args.caso or args.todos):
                raise ValueError("detener se aplica a la ejecución activa; no necesita selector.")
            en_marcha = activo(directorio)
            if args.accion == "detener" and en_marcha:
                (directorio / "detener").touch(mode=0o600)
                actualizar(directorio, parada_solicitada=True)
            respuesta = consultar_estado(ruta, args.caso, args.todos)
            if args.accion == "detener":
                respuesta["mensaje"] = (
                    "Parada al terminar el caso actual; no se interrumpe al modelo."
                )
        print(json.dumps(respuesta, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError) as error:
        print(json.dumps({"error": str(error)[:500]}, ensure_ascii=False))
        raise SystemExit(2) from None


if __name__ == "__main__":
    principal()
