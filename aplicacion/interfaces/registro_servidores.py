"""Formato de alta compartido por Telegram y Slack."""

from dataclasses import dataclass

from aplicacion.esquemas.inventario import CrearServidor
from aplicacion.modelos.enumeraciones import TipoCredencialConexion
from aplicacion.servicios.gestor_alta_servidores import AltaSSH

ARGUMENTOS_REGISTRO = "<nombre> <host> <puerto> <usuario>"
EJEMPLO_REGISTRO = "VPS1 192.0.2.10 22 operador"


@dataclass(slots=True)
class AltaPendiente:
    ssh: AltaSSH
    codigo_aleatorio: str
    vence_en: float
    confirmada: bool
    id_solicitud_contrasena: int | None = None


def interpretar_registro_simple(argumentos: list[str]) -> CrearServidor:
    nombre, host, puerto, usuario = argumentos
    if not puerto.isascii() or not puerto.isdecimal() or len(puerto) > 5:
        raise ValueError("Puerto incorrecto.")
    return CrearServidor(
        nombre=nombre,
        direccion=host,
        puerto_ssh=int(puerto),
        usuario_conexion=usuario,
        sistema_operativo="linux",
        referencia_credencial="archivo:pendiente",
    )


def interpretar_registro(argumentos: list[str]) -> CrearServidor:
    """Acepta datos de inventario y una referencia local, sin material secreto."""

    if len(argumentos) != 7:
        raise ValueError("Se requieren siete argumentos.")
    nombre, host, puerto, usuario, sistema, referencia, huella = argumentos
    if not puerto.isascii() or not puerto.isdecimal() or len(puerto) > 5 or not huella:
        raise ValueError("Puerto o huella incorrectos.")
    if referencia.startswith("archivo:"):
        tipo = TipoCredencialConexion.CLAVE_SSH
    elif referencia == "agente:predeterminado":
        tipo = TipoCredencialConexion.AGENTE_SSH
    else:
        raise ValueError("Referencia SSH incorrecta.")
    return CrearServidor(
        nombre=nombre,
        direccion=host,
        puerto_ssh=int(puerto),
        usuario_conexion=usuario,
        sistema_operativo=sistema,
        tipo_credencial=tipo,
        referencia_credencial=referencia,
        huella_clave_host=huella,
    )
