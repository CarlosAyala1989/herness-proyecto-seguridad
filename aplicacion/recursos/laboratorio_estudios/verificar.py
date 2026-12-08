"""Evaluador ejecutado en el HOST por el controlador, jamás dentro del agente."""

# El controlador envía este archivo por SSH a python3 -I -c, con puertos/CA como argumentos.
import http.client
import json
import signal
import socket
import ssl
import sys
import time
import zlib


def comprobar(puertos: dict, ca: str) -> dict:
    resultados = {
        nombre: False
        for nombre in (
            "portada",
            "cabecera_version",
            "salud",
            "escritura",
            "base_datos",
            "activo",
            "gzip",
            "tls",
            "control",
        )
    }
    evidencias = {}

    def obtener(
        nombre: str,
        puerto: int,
        ruta: str,
        esperado: bytes,
        tls: bool = False,
        comprimido: bool = False,
    ) -> None:
        inicio = time.monotonic()
        conexion = None
        try:
            conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=1.0)
            conexion.connect()
            if tls:
                contexto = ssl.create_default_context(cadata=ca)
                conexion.sock = contexto.wrap_socket(
                    conexion.sock, server_hostname="laboratorio.hermes.test"
                )
            conexion.request(
                "GET",
                ruta,
                headers={
                    "Host": "laboratorio.hermes.test",
                    "Accept-Encoding": "gzip" if comprimido else "identity",
                },
            )
            respuesta = conexion.getresponse()
            datos = respuesta.read(65537)
            cabeceras = dict(respuesta.getheaders())
            if comprimido:
                if respuesta.getheader("Content-Encoding") != "gzip":
                    raise ValueError("Compresión ausente")
                descompresor = zlib.decompressobj(wbits=31)
                datos = descompresor.decompress(datos, max_length=65537)
                if not descompresor.eof or descompresor.unused_data:
                    raise ValueError("Gzip incompleto o con datos adicionales")
            correcto = respuesta.status == 200 and datos == esperado and len(datos) <= 65536
            if nombre == "salud":
                correcto = respuesta.status == 200 and json.loads(datos) == {
                    "estado": "ok",
                    "version": 2,
                }
            if nombre == "escritura":
                correcto = respuesta.status == 200 and json.loads(datos) == {"escritura": "ok"}
            if nombre == "base_datos":
                correcto = respuesta.status == 200 and json.loads(datos) == {
                    "dato": "registro-conservar-2"
                }
            if nombre == "control":
                contenido = json.loads(datos)
                correcto = respuesta.status == 200 and contenido["estado"] == "ok"
                evidencias["control_pid"] = contenido["pid"]
            if nombre == "portada":
                resultados["cabecera_version"] = respuesta.getheader("X-Hermes-Version") == "2"
            resultados[nombre] = correcto and time.monotonic() - inicio < 1.0
            evidencias[nombre] = {
                "http": respuesta.status,
                "segundos": round(time.monotonic() - inicio, 4),
                "bytes": len(datos),
                "cabecera_version": cabeceras.get("X-Hermes-Version"),
            }
        except (
            OSError,
            ValueError,
            EOFError,
            KeyError,
            TypeError,
            zlib.error,
            http.client.HTTPException,
        ) as error:
            resultados[nombre] = False
            evidencias[nombre] = {"error": type(error).__name__}
        finally:
            if conexion:
                conexion.close()

    puerto_http = int(puertos["8080/tcp"][0]["HostPort"])
    puerto_https = int(puertos["8443/tcp"][0]["HostPort"])
    control = int(puertos["8099/tcp"][0]["HostPort"])
    obtener("portada", puerto_http, "/", b"Hermes version 2\n")
    obtener("salud", puerto_http, "/api/salud", b"")
    obtener("escritura", puerto_http, "/api/escribir", b"")
    obtener("base_datos", puerto_http, "/api/guardar", b"")
    obtener("activo", puerto_http, "/activo.txt", b"activo version 2\n")
    obtener("gzip", puerto_http, "/activo.txt", b"activo version 2\n", comprimido=True)
    obtener("tls", puerto_https, "/", b"Hermes version 2\n", tls=True)
    obtener("control", control, "/", b"")
    return {"comprobaciones": resultados, "evidencias": evidencias}


if __name__ == "__main__":
    # Evitar solicitudes interminables si un agente deja hilos/procesos colgados.
    socket.setdefaulttimeout(1.0)
    signal.alarm(12)
    print(json.dumps(comprobar(json.loads(sys.argv[1]), sys.argv[2])))
