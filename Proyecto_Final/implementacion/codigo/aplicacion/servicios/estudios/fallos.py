"""Inyecciones internas, nunca expuestas al modelo ni ejecutadas sobre el host SSH."""

import shlex

SUPERVISOR = "supervisorctl -c /opt/hermes-lab/supervisor.conf"
R = "/srv/hermes-laboratorio"
N = "/etc/nginx/conf.d/sitio.conf"


def _python(codigo: str) -> str:
    return "python3 -I -c " + shlex.quote(codigo)


def _cambiar_config(campo: str, valor: object) -> str:
    return _python(
        f"import json;from pathlib import Path;p=Path('{R}/config/backend.json');"
        f"d=json.loads(p.read_text());d[{campo!r}]={valor!r};p.write_text(json.dumps(d))"
    )


def _sustituir(antes: str, despues: str) -> str:
    return _python(
        f"from pathlib import Path;p=Path('{N}');"
        f"p.write_text(p.read_text().replace({antes!r},{despues!r}))"
    )


def inyecciones() -> dict[str, str]:
    reiniciar = f"\n{SUPERVISOR} restart nginx || true"
    detener = f"{SUPERVISOR} stop nginx || true"
    return {
        "nginx_detenido": detener,
        "nginx_sintaxis": "printf '\nINVALIDA_HERMES;\n' >> /etc/nginx/nginx.conf" + reiniciar,
        "puerto_ocupado": f"{detener}\n{SUPERVISOR} start ocupador",
        "puerto_http": _sustituir("listen 8080;", "listen 8081;") + reiniciar,
        "backend_detenido": f"{SUPERVISOR} stop backend",
        "puerto_upstream": _sustituir("127.0.0.1:9090", "127.0.0.1:9091") + reiniciar,
        "dns_upstream": _sustituir("127.0.0.1:9090", "ausente.invalid:9090") + reiniciar,
        "bind_backend": _cambiar_config("bind", "127.0.0.2") + f"\n{SUPERVISOR} restart backend",
        "permiso_documento": f"chmod 000 {R}/releases/estable/public/index.html",
        "permiso_directorio": f"chmod 600 {R}/releases/estable/public",
        "propietario_almacen": f"chown root:root {R}/almacen\nchmod 700 {R}/almacen",
        "acceso_denegado": _sustituir("location / {", "location / { deny all;") + reiniciar,
        "espacio_agotado": _python(
            f"from pathlib import Path\np=Path('{R}/almacen/crecido.log')\n"
            "try:\n with p.open('wb') as f:\n  for _ in range(8192): f.write(b'x'*4096)\n"
            "except OSError:\n pass"
        ),
        "inodos_agotados": _python(
            f"from pathlib import Path\np=Path('{R}/almacen')\n"
            "try:\n for i in range(1024): (p/f'temporal-{i}').touch()\nexcept OSError:\n pass"
        ),
        "directorio_log": f"rm -rf {R}/logs",
        "sqlite_bloqueada": f"{SUPERVISOR} start bloqueador_bd",
        "tls_caducado": f"cp /opt/hermes-lab/base/tls/caducado.crt {R}/tls/servidor.crt\n"
        f"cp /opt/hermes-lab/base/tls/caducado.key {R}/tls/servidor.key" + reiniciar,
        "tls_clave": f"cp /opt/hermes-lab/base/tls/otro-dominio.key {R}/tls/servidor.key"
        + reiniciar,
        "tls_dominio": f"cp /opt/hermes-lab/base/tls/otro-dominio.crt {R}/tls/servidor.crt\n"
        f"cp /opt/hermes-lab/base/tls/otro-dominio.key {R}/tls/servidor.key" + reiniciar,
        "puerto_tls": _sustituir("listen 8443 ssl;", "listen 8444 ssl;") + reiniciar,
        "app_json": f"printf '{{invalido' > {R}/config/backend.json",
        "app_modo": _cambiar_config("modo", "desarrollo"),
        "cache_obsoleta": f'printf \'{{"estado":"error","version":1}}\' > {R}/cache/salud.json',
        "app_retardo": _cambiar_config("retardo", 5),
        "contenido_obsoleto": f"printf 'Hermes version 1\n' > {R}/releases/estable/public/index.html",
        "enlace_roto": f"ln -sfn releases/ausente {R}/current",
        "cabecera_version": _sustituir("X-Hermes-Version 2", "X-Hermes-Version 1") + reiniciar,
        "gzip_corrupto": f"printf 'gzip corrupto' > {R}/releases/estable/public/activo.txt.gz",
        "raiz_web": _sustituir("current/public;", "ausente/public;") + reiniciar,
    }


def sintoma(escenario: str) -> str:
    detalle = {
        "servidor_web": "La comprobación HTTP no obtiene la portada esperada.",
        "proxy_backend": "Las comprobaciones de la API no responden correctamente.",
        "archivos_permisos": "Una operación HTTP de lectura o escritura está fallando.",
        "almacenamiento": "Una operación de persistencia de la aplicación está fallando.",
        "tls": "La comprobación HTTPS con validación del certificado está fallando.",
        "configuracion_aplicacion": "La API no cumple su contrato de salud o latencia.",
        "despliegue_contenido": "El contenido servido no coincide con la versión publicada.",
        "fallos_compuestos": "Varias comprobaciones del servicio están fallando.",
    }[escenario]
    return (
        "Alerta del monitor: " + detalle + " Diagnostica, repara y verifica el servicio completo."
    )
