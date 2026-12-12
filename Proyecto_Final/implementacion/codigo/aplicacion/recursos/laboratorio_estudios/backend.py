"""Aplicación deliberadamente pequeña con dependencias observables y datos conservables."""

import json
import os
import sqlite3
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path("/srv/hermes-laboratorio")


class Peticion(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        try:
            if "--control" in sys.argv:
                respuesta = {"estado": "ok", "pid": os.getpid()}
            else:
                config = json.loads((RAIZ / "config/backend.json").read_text())
                if config.get("modo") != "produccion":
                    raise ValueError("Se requiere modo produccion")
                time.sleep(float(config["retardo"]))
                with (RAIZ / "logs/backend.log").open("a") as log:
                    log.write(self.path + "\n")
                if self.path == "/api/escribir":
                    with tempfile.NamedTemporaryFile(dir=RAIZ / "almacen") as prueba:
                        prueba.write(b"ok")
                        prueba.flush()
                    respuesta = {"escritura": "ok"}
                elif self.path == "/api/guardar":
                    with sqlite3.connect(RAIZ / "datos/aplicacion.sqlite", timeout=0.2) as conexion:
                        conexion.execute("UPDATE datos SET valor=valor WHERE id=1")
                        valor = conexion.execute("SELECT valor FROM datos WHERE id=1").fetchone()[0]
                    respuesta = {"dato": valor}
                elif self.path == "/api/salud":
                    respuesta = json.loads((RAIZ / "cache/salud.json").read_text())
                else:
                    self.send_error(404)
                    return
            contenido = json.dumps(respuesta).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(contenido)))
            self.end_headers()
            self.wfile.write(contenido)
        except (OSError, ValueError, KeyError, sqlite3.Error) as error:
            self.send_error(503, type(error).__name__)

    def log_message(self, formato: str, *argumentos: object) -> None:
        pass


if __name__ == "__main__":
    if "--bloquear" in sys.argv:
        conexion = sqlite3.connect(RAIZ / "datos/aplicacion.sqlite")
        conexion.execute("BEGIN EXCLUSIVE")
        time.sleep(7200)
    else:
        control = "--control" in sys.argv
        config = {} if control else json.loads((RAIZ / "config/backend.json").read_text())
        ThreadingHTTPServer(
            (
                "0.0.0.0" if control else config.get("bind", "127.0.0.1"),  # noqa: S104 -- solo red interna Docker
                8099 if control else 9090,
            ),
            Peticion,
        ).serve_forever()
