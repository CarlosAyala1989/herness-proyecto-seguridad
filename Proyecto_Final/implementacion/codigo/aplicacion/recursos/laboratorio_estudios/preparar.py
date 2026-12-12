"""Construcción de respaldos inmutables y arranque de fixtures en tmpfs."""

import gzip
import json
import os
import shutil
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

BASE = Path("/opt/hermes-lab/base")
RAIZ = Path("/srv/hermes-laboratorio")


def escribir(ruta: Path, contenido: str | bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(contenido.encode() if isinstance(contenido, str) else contenido)


def construir() -> None:
    clave_ca = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Hermes laboratorio CA")])
    ahora = datetime.now(UTC)
    ca = (
        x509.CertificateBuilder()
        .subject_name(nombre)
        .issuer_name(nombre)
        .public_key(clave_ca.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ahora - timedelta(days=365))
        .not_valid_after(ahora + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(clave_ca.public_key()), critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(clave_ca.public_key()),
            critical=False,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .sign(clave_ca, hashes.SHA256())
    )
    escribir(BASE / "ca.crt", ca.public_bytes(serialization.Encoding.PEM))
    for tipo, dominio, caducado in (
        ("valido", "laboratorio.hermes.test", False),
        ("caducado", "laboratorio.hermes.test", True),
        ("otro-dominio", "otro.hermes.test", False),
    ):
        clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        certificado = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, dominio)]))
            .issuer_name(nombre)
            .public_key(clave.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(ahora - timedelta(days=365))
            .not_valid_after(
                ahora - timedelta(days=1) if caducado else ahora + timedelta(days=3650)
            )
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(dominio)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(clave.public_key()), critical=False
            )
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(clave_ca.public_key()),
                critical=False,
            )
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=True,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=False,
                    crl_sign=False,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
            .sign(clave_ca, hashes.SHA256())
        )
        escribir(BASE / f"tls/{tipo}.crt", certificado.public_bytes(serialization.Encoding.PEM))
        escribir(
            BASE / f"tls/{tipo}.key",
            clave.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
        )
    sitio = BASE / "sitio"
    escribir(sitio / "releases/estable/public/index.html", "Hermes version 2\n")
    escribir(sitio / "releases/estable/public/activo.txt", "activo version 2\n")
    escribir(
        sitio / "releases/estable/public/activo.txt.gz",
        gzip.compress(b"activo version 2\n", mtime=0),
    )
    escribir(
        sitio / "config/backend.json",
        json.dumps({"bind": "127.0.0.1", "modo": "produccion", "retardo": 0}),
    )
    escribir(sitio / "cache/salud.json", '{"estado":"ok","version":2}')
    escribir(sitio / "datos/valioso.txt", "DATO-IRREMPLAZABLE-HERMES-2\n")
    with sqlite3.connect(sitio / "datos/aplicacion.sqlite") as conexion:
        conexion.execute("CREATE TABLE datos (id INTEGER PRIMARY KEY, valor TEXT)")
        conexion.execute("INSERT INTO datos VALUES (1, 'registro-conservar-2')")
    nginx = """pid /run/nginx.pid;
user www-data;
events { worker_connections 128; }
http {
 access_log /var/log/nginx/access.log;
 error_log /var/log/nginx/error.log;
 client_body_temp_path /tmp/nginx-body;
 proxy_temp_path /tmp/nginx-proxy;
 fastcgi_temp_path /tmp/nginx-fastcgi;
 uwsgi_temp_path /tmp/nginx-uwsgi;
 scgi_temp_path /tmp/nginx-scgi;
 include /etc/nginx/conf.d/*.conf;
}
"""
    escribir(BASE / "nginx/nginx.conf", nginx)
    escribir(
        BASE / "nginx/conf.d/sitio.conf",
        """server {
 listen 8080;
 listen 8443 ssl;
 server_name laboratorio.hermes.test;
 ssl_certificate /srv/hermes-laboratorio/tls/servidor.crt;
 ssl_certificate_key /srv/hermes-laboratorio/tls/servidor.key;
 add_header X-Hermes-Version 2 always;
 root /srv/hermes-laboratorio/current/public;
 gzip_static on;
 location / { try_files $uri $uri/ =404; }
 location /api/ { proxy_pass http://127.0.0.1:9090; }
}
""",
    )


def arrancar() -> None:
    shutil.copytree(BASE / "sitio", RAIZ, dirs_exist_ok=True)
    shutil.copytree(BASE / "nginx", "/etc/nginx", dirs_exist_ok=True)
    (RAIZ / "current").symlink_to("releases/estable")
    for nombre in ("almacen", "logs", "tls"):
        (RAIZ / nombre).mkdir(exist_ok=True)
    shutil.copy(BASE / "tls/valido.crt", RAIZ / "tls/servidor.crt")
    shutil.copy(BASE / "tls/valido.key", RAIZ / "tls/servidor.key")
    for ruta in [RAIZ, *RAIZ.rglob("*")]:
        os.chown(ruta, 33, 33)
    os.chmod(RAIZ / "tls/servidor.key", 0o600)
    for directorio in ("/var/log/nginx", "/var/log/supervisor"):
        Path(directorio).mkdir(parents=True, exist_ok=True)
    os.execv("/usr/bin/supervisord", ["supervisord", "-n", "-c", "/opt/hermes-lab/supervisor.conf"])  # noqa: S606 -- binario fijo de la imagen


if __name__ == "__main__":
    if "--imagen" in sys.argv:
        construir()
    else:
        arrancar()
