"""Alta interactiva de un servidor desde la terminal de Hermes."""

import argparse
import asyncio
import sys
from getpass import getpass
from uuid import uuid4

import asyncssh
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from aplicacion.base_datos import crear_fabrica_sesiones, crear_motor_base_datos
from aplicacion.conexiones.transporte_ssh import crear_transporte_ssh
from aplicacion.configuracion import Configuracion, obtener_configuracion
from aplicacion.errores import ErrorHermes, ErrorNoAutenticado
from aplicacion.esquemas.inventario import CrearServidor
from aplicacion.modelos.acceso import Usuario
from aplicacion.modelos.enumeraciones import CanalAuditoria, SistemaOperativo
from aplicacion.seguridad.autenticacion import comprobar_permiso_usuario
from aplicacion.seguridad.contrasenas import ejecutar_verificacion_simulada, verificar_contrasena
from aplicacion.servicios.auditoria import ContextoAuditoria
from aplicacion.servicios.gestor_alta_servidores import (
    autorizar_y_registrar,
    preparar_alta,
    verificar_y_registrar,
)


def solicitar_datos() -> tuple[CrearServidor, bool]:
    nombre = input("Nombre en Hermes (por ejemplo VPS1): ").strip()
    direccion = input("IP o nombre del servidor [127.0.0.1]: ").strip() or "127.0.0.1"
    puerto = input("Puerto SSH [22]: ").strip() or "22"
    plataforma = input("Sistema [linux/windows_server; por defecto linux]: ").strip() or "linux"
    if not puerto.isascii() or not puerto.isdecimal() or len(puerto) > 5:
        raise ValueError("Introduce un puerto SSH válido.")
    if plataforma not in (SistemaOperativo.LINUX, SistemaOperativo.WINDOWS_SERVER):
        raise ValueError("Selecciona linux o windows_server.")
    usuario = input("Usuario SSH de destino: ").strip()
    huella = input("Huella SHA256 de la clave de host verificada por consola: ").strip()
    if not huella:
        raise ValueError("Introduce la huella SSH obtenida por un canal de confianza.")
    modo = input(
        "Acceso SSH [1: clave preparada, 2: contraseña para autorizar una clave]: "
    ).strip()
    if modo == "2" and plataforma == SistemaOperativo.LINUX:
        referencia = f"archivo:hermes-{uuid4().hex}"
    elif modo == "1":
        nombre_clave = input(
            "Ruta de la clave relativa al directorio de claves de Hermes: "
        ).strip()
        referencia = f"archivo:{nombre_clave}"
    else:
        raise ValueError(
            "Selecciona 1 o 2. La autorización por contraseña admite servidores Linux."
        )
    datos = CrearServidor(
        nombre=nombre,
        direccion=direccion,
        puerto_ssh=int(puerto),
        usuario_conexion=usuario,
        sistema_operativo=SistemaOperativo(plataforma),
        huella_clave_host=huella,
        referencia_credencial=referencia,
    )
    return datos, modo == "2"


async def autenticar_operador(sesion: AsyncSession) -> Usuario:
    nombre = (
        (await asyncio.to_thread(input, "Usuario administrador de Hermes [administrador_local]: "))
        .strip()
        .lower()
    )
    clave = getpass("Contraseña de Hermes: ")
    usuario = await sesion.scalar(
        select(Usuario).where(Usuario.nombre_usuario == (nombre or "administrador_local"))
    )
    if usuario is None:
        ejecutar_verificacion_simulada(clave)
        raise ErrorNoAutenticado()
    if not verificar_contrasena(clave, usuario.hash_contrasena) or not usuario.activo:
        raise ErrorNoAutenticado()
    await comprobar_permiso_usuario(sesion, None, usuario, "gestionar_inventario")
    return usuario


async def registrar_con_clave(
    sesion: AsyncSession, datos: CrearServidor, usuario: Usuario, cfg: Configuracion
) -> int:
    servidor = await verificar_y_registrar(
        sesion,
        datos,
        usuario,
        cfg,
        lambda servidor: crear_transporte_ssh(servidor, cfg),
        ContextoAuditoria(CanalAuditoria.SISTEMA, None, None),
    )
    return servidor.id_servidor


async def ejecutar() -> None:
    cfg = obtener_configuracion()
    datos, usar_contrasena = solicitar_datos()
    motor = crear_motor_base_datos(cfg)
    try:
        async with crear_fabrica_sesiones(motor)() as sesion:
            usuario = await autenticar_operador(sesion)
            clave_host = await preparar_alta(sesion, datos, cfg)
            if usar_contrasena:
                servidor = await autorizar_y_registrar(
                    sesion,
                    datos,
                    usuario,
                    cfg,
                    clave_host,
                    getpass("Contraseña SSH de destino, solo para instalar la clave: "),
                    lambda servidor: crear_transporte_ssh(servidor, cfg),
                    ContextoAuditoria(CanalAuditoria.SISTEMA, None, None),
                )
                identificador = servidor.id_servidor
            else:
                identificador = await registrar_con_clave(sesion, datos, usuario, cfg)
            print(f"Servidor {datos.nombre} verificado y registrado con ID {identificador}.")
    finally:
        await motor.dispose()


def principal() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.parse_args()
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        print("Usa una terminal interactiva para introducir las credenciales.", file=sys.stderr)
        return 1
    try:
        asyncio.run(ejecutar())
    except ErrorHermes as error:
        print(error.mensaje, file=sys.stderr)
        return 1
    except ValidationError:
        print(
            "Revisa el nombre, dirección, puerto, usuario, referencia y huella SSH.",
            file=sys.stderr,
        )
        return 1
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (asyncssh.Error, TimeoutError, OSError, SQLAlchemyError):
        print(
            "El alta falló. Comprueba SSH, la credencial, los permisos locales y MariaDB.",
            file=sys.stderr,
        )
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nRegistro interrumpido.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
