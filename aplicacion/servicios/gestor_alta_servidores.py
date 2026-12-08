"""Verificación SSH previa al alta de un servidor en el inventario."""

import asyncio
import fcntl
import hmac
import logging
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from shlex import quote
from uuid import uuid4

import asyncssh
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from aplicacion.conexiones.errores import (
    ErrorAutenticacionSSH,
    ErrorConfiguracionSSH,
    ErrorIdentidadServidorSSH,
    ErrorServidorSSHNoDisponible,
    ErrorTiempoEsperaSSH,
)
from aplicacion.conexiones.transporte_ssh import TAMANO_MAXIMO_HOSTS_CONOCIDOS
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorConflictoDatos
from aplicacion.esquemas.inventario import CrearServidor
from aplicacion.modelos.acceso import Usuario
from aplicacion.modelos.servidor import Servidor
from aplicacion.servicios.auditoria import ContextoAuditoria
from aplicacion.servicios.gestor_conexiones import FabricaTransporteRemoto, obtener_adaptador
from aplicacion.servicios.gestor_inventario import crear_servidor

registrador = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AltaSSH:
    datos: CrearServidor
    clave_host: asyncssh.SSHKey
    conocida: bool


# Recibe exclusivamente la línea de la clave pública generada localmente.
INSTALAR_CLAVE = r"""
set -eu
umask 077
IFS= read -r clave
directorio="$HOME/.ssh"
flock -x -w 5 9
mkdir -p -- "$directorio"
test ! -L "$directorio/authorized_keys"
printf '\n%s\n' "$clave" >> "$directorio/authorized_keys"
"""
RETIRAR_CLAVE = r"""
set -eu
umask 077
IFS= read -r clave
directorio="$HOME/.ssh"
archivo="$directorio/authorized_keys"
flock -x -w 5 9
test ! -L "$archivo"
if ! test -f "$archivo" || ! grep -Fxq -- "$clave" "$archivo"; then exit 0; fi
temporal=$(mktemp "$directorio/authorized_keys.XXXXXX")
trap 'rm -f -- "$temporal"' EXIT
awk -v clave="$clave" '$0 != clave' "$archivo" > "$temporal"
mv -f -- "$temporal" "$archivo"
"""


async def obtener_clave_host(
    datos: CrearServidor,
    cfg: Configuracion,
    conocidas: tuple[asyncssh.SSHKey, ...] | None = None,
) -> asyncssh.SSHKey:
    # Un mismo sshd puede presentar varias claves de host. Buscar la que
    # corresponde a la huella aportada antes de solicitar la contraseña.
    algoritmos = (
        ("ssh-ed25519",),
        ("ecdsa-sha2-nistp256",),
        ("ecdsa-sha2-nistp384",),
        ("ecdsa-sha2-nistp521",),
        ("rsa-sha2-512", "rsa-sha2-256"),
    )
    async with asyncio.timeout(cfg.tiempo_conexion_ssh_segundos):
        for opciones in algoritmos:
            try:
                clave = await asyncssh.get_server_host_key(
                    datos.direccion, datos.puerto_ssh, server_host_key_algs=opciones, config=None
                )
            except (asyncssh.KeyExchangeFailed, asyncssh.ConnectionLost):
                continue
            if clave is None:
                continue
            if datos.huella_clave_host:
                if hmac.compare_digest(clave.get_fingerprint("sha256"), datos.huella_clave_host):
                    return clave
            elif conocidas is not None and (not conocidas or clave in conocidas):
                return clave
    raise ValueError("La huella presentada por el servidor no coincide con la verificada.")


def guardar_host_verificado(ruta: Path, datos: CrearServidor, clave: asyncssh.SSHKey) -> None:
    ruta = ruta.expanduser()
    ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(ruta, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "r+b", buffering=0) as archivo:
        estado = os.fstat(archivo.fileno())
        if (
            not stat.S_ISREG(estado.st_mode)
            or estado.st_uid != os.geteuid()
            or estado.st_mode & 0o022
        ):
            raise ValueError("El archivo de hosts conocidos debe ser regular, propio y seguro.")
        fcntl.flock(archivo.fileno(), fcntl.LOCK_EX)
        contenido = archivo.read(TAMANO_MAXIMO_HOSTS_CONOCIDOS + 1)
        if len(contenido) > TAMANO_MAXIMO_HOSTS_CONOCIDOS:
            raise ValueError("El archivo de hosts conocidos supera el límite permitido.")
        claves, _, revocadas, *_ = asyncssh.match_known_hosts(
            contenido, datos.direccion, "", datos.puerto_ssh
        )
        if clave in revocadas or (claves and clave not in claves):
            raise ValueError("El destino tiene una clave revocada o diferente en hosts conocidos.")
        if clave in claves:
            return
        host = (
            datos.direccion if datos.puerto_ssh == 22 else f"[{datos.direccion}]:{datos.puerto_ssh}"
        )
        separador = b"\n" if contenido and not contenido.endswith(b"\n") else b""
        linea = separador + host.encode("ascii") + b" " + clave.export_public_key()
        if len(contenido) + len(linea) > TAMANO_MAXIMO_HOSTS_CONOCIDOS:
            raise ValueError("El archivo de hosts conocidos supera el límite permitido.")
        if archivo.write(linea) != len(linea):
            archivo.truncate(len(contenido))
            raise OSError("No se pudo guardar la clave de host completa.")


async def verificar_y_registrar(
    sesion: AsyncSession,
    datos: CrearServidor,
    usuario: Usuario,
    cfg: Configuracion,
    fabrica_transporte: FabricaTransporteRemoto,
    contexto: ContextoAuditoria,
) -> Servidor:
    adaptador = obtener_adaptador(datos.sistema_operativo)
    transporte = fabrica_transporte(Servidor(**datos.model_dump()))
    try:
        resultado = await transporte.ejecutar_comando_controlado(
            adaptador.comando_deteccion,
            cfg.tiempo_operacion_ssh_segundos,
            cfg.limite_salida_ssh_bytes,
        )
        adaptador.interpretar_deteccion(resultado)
    finally:
        await transporte.cerrar()
    return await crear_servidor(
        sesion,
        datos,
        usuario,
        None,
        contexto_auditoria=contexto,
    )


async def comprobar_destino_nuevo(sesion: AsyncSession, datos: CrearServidor) -> None:
    existente = await sesion.scalar(
        select(Servidor.id_servidor)
        .where(
            or_(
                Servidor.nombre == datos.nombre,
                (Servidor.direccion == datos.direccion) & (Servidor.puerto_ssh == datos.puerto_ssh),
            )
        )
        .limit(1)
    )
    if existente is not None:
        raise ErrorConflictoDatos("Ya existe un servidor con ese nombre o destino.")


async def preparar_alta(
    sesion: AsyncSession, datos: CrearServidor, cfg: Configuracion
) -> asyncssh.SSHKey:
    """Verifica que el destino sea nuevo y deja la clave de host lista para SSH."""
    await comprobar_destino_nuevo(sesion, datos)
    if datos.huella_clave_host is None:
        raise ErrorConfiguracionSSH("Introduzca una huella SHA256 de host verificada.")
    try:
        clave_host = await obtener_clave_host(datos, cfg)
    except TimeoutError:
        raise ErrorTiempoEsperaSSH() from None
    except (asyncssh.Error, OSError):
        raise ErrorServidorSSHNoDisponible() from None
    except ValueError:
        raise ErrorIdentidadServidorSSH() from None

    try:
        await asyncio.to_thread(
            guardar_host_verificado, cfg.archivo_hosts_conocidos_ssh, datos, clave_host
        )
    except (ValueError, asyncssh.Error, OSError):
        raise ErrorConfiguracionSSH(
            "No se pudo guardar la clave de host. Revisa los permisos y las claves existentes."
        ) from None
    return clave_host


def leer_claves_host(
    ruta: Path, datos: CrearServidor
) -> tuple[tuple[asyncssh.SSHKey, ...], tuple[asyncssh.SSHKey, ...]]:
    try:
        fd = os.open(ruta.expanduser(), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return (), ()
    with os.fdopen(fd, "rb") as archivo:
        estado = os.fstat(fd)
        if (
            not stat.S_ISREG(estado.st_mode)
            or estado.st_uid != os.geteuid()
            or estado.st_mode & 0o022
        ):
            raise ValueError("El archivo de hosts conocidos no es seguro.")
        fcntl.flock(fd, fcntl.LOCK_SH)
        contenido = archivo.read(TAMANO_MAXIMO_HOSTS_CONOCIDOS + 1)
        if len(contenido) > TAMANO_MAXIMO_HOSTS_CONOCIDOS:
            raise ValueError("El archivo de hosts conocidos supera el límite permitido.")
    claves, _, revocadas, *_ = asyncssh.match_known_hosts(
        contenido, datos.direccion, "", datos.puerto_ssh
    )
    return tuple(claves), tuple(revocadas)


async def preparar_alta_simple(
    sesion: AsyncSession, datos: CrearServidor, cfg: Configuracion
) -> AltaSSH:
    await comprobar_destino_nuevo(sesion, datos)
    try:
        claves, revocadas = await asyncio.to_thread(
            leer_claves_host, cfg.archivo_hosts_conocidos_ssh, datos
        )
    except (ValueError, OSError, asyncssh.Error):
        raise ErrorConfiguracionSSH("Revisa el archivo de hosts conocidos de Hermes.") from None
    try:
        clave = await obtener_clave_host(datos, cfg, conocidas=claves)
    except ValueError:
        raise ErrorIdentidadServidorSSH() from None
    except TimeoutError:
        raise ErrorTiempoEsperaSSH() from None
    except (OSError, asyncssh.Error):
        raise ErrorServidorSSHNoDisponible() from None
    if clave in revocadas:
        raise ErrorIdentidadServidorSSH()
    registro = datos.model_copy(
        update={
            "referencia_credencial": f"archivo:hermes-{uuid4().hex}",
            "huella_clave_host": clave.get_fingerprint("sha256"),
        }
    )
    return AltaSSH(registro, clave, bool(claves))


async def autorizar_y_registrar(
    sesion: AsyncSession,
    datos: CrearServidor,
    usuario: Usuario,
    cfg: Configuracion,
    clave_host: asyncssh.SSHKey,
    contrasena: str,
    fabrica_transporte: FabricaTransporteRemoto,
    contexto: ContextoAuditoria,
) -> Servidor:
    if not contrasena:
        raise ErrorConfiguracionSSH("La contraseña SSH no puede quedar vacía.")
    nombre = datos.referencia_credencial.removeprefix("archivo:")
    clave = asyncssh.generate_private_key("ssh-ed25519", comment=nombre)
    linea = "restrict " + clave.export_public_key().decode("ascii")
    ruta = cfg.directorio_credenciales_ssh.expanduser() / nombre
    try:
        ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        conexion = await asyncssh.connect(
            datos.direccion,
            datos.puerto_ssh,
            username=datos.usuario_conexion,
            password=contrasena,
            known_hosts=([clave_host], [], []),
            preferred_auth="password",
            client_keys=[],
            agent_path=None,
            config=None,
            connect_timeout=cfg.tiempo_conexion_ssh_segundos,
            login_timeout=cfg.tiempo_autenticacion_ssh_segundos,
        )
    except asyncssh.HostKeyNotVerifiable:
        raise ErrorIdentidadServidorSSH() from None
    except asyncssh.PermissionDenied:
        raise ErrorAutenticacionSSH() from None
    except TimeoutError:
        raise ErrorTiempoEsperaSSH() from None
    except (asyncssh.Error, OSError):
        raise ErrorConfiguracionSSH(
            "Comprueba la conexión SSH y el directorio de claves."
        ) from None
    del contrasena
    async with conexion:
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as archivo:
                archivo.write(clave.export_private_key())
        except BaseException:
            ruta.unlink(missing_ok=True)
            raise
        try:
            await ejecutar_alta_remota(conexion, INSTALAR_CLAVE, linea, cfg)
            return await verificar_y_registrar(
                sesion, datos, usuario, cfg, fabrica_transporte, contexto
            )
        except SQLAlchemyError:
            # La base puede haber confirmado el alta antes de perderse la conexión.
            raise ErrorConfiguracionSSH(
                f"Comprueba el inventario. La clave {nombre} queda disponible para reintentar."
            ) from None
        except BaseException:
            try:
                await ejecutar_alta_remota(conexion, RETIRAR_CLAVE, linea, cfg)
            except (asyncssh.Error, TimeoutError, OSError):
                registrador.warning("No se pudo retirar la clave de alta %s.", nombre)
            ruta.unlink(missing_ok=True)
            raise


async def ejecutar_alta_remota(
    conexion: asyncssh.SSHClientConnection, guion: str, linea: str, cfg: Configuracion
) -> None:
    await conexion.run(
        "sh -c " + quote(guion) + ' 9< "$HOME"',
        input=linea,
        timeout=cfg.tiempo_operacion_ssh_segundos,
        check=True,
    )


async def completar_alta_simple(
    sesion: AsyncSession,
    alta: AltaSSH,
    usuario: Usuario,
    cfg: Configuracion,
    contrasena: str,
    fabrica_transporte: FabricaTransporteRemoto,
    contexto: ContextoAuditoria,
) -> Servidor:
    await comprobar_destino_nuevo(sesion, alta.datos)
    try:
        await asyncio.to_thread(
            guardar_host_verificado, cfg.archivo_hosts_conocidos_ssh, alta.datos, alta.clave_host
        )
    except (ValueError, OSError, asyncssh.Error):
        raise ErrorConfiguracionSSH("Revisa las claves de host y sus permisos.") from None
    try:
        return await autorizar_y_registrar(
            sesion,
            alta.datos,
            usuario,
            cfg,
            alta.clave_host,
            contrasena,
            fabrica_transporte,
            contexto,
        )
    except asyncssh.ProcessError:
        raise ErrorConfiguracionSSH(
            "La cuenta SSH necesita permiso para autorizar una clave en su cuenta Linux."
        ) from None
    except TimeoutError:
        raise ErrorTiempoEsperaSSH() from None
    except (asyncssh.Error, OSError):
        raise ErrorConfiguracionSSH(
            "Comprueba SSH y los permisos del directorio de claves."
        ) from None
