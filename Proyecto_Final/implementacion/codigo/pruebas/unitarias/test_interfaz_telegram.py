"""Pruebas de la interfaz Telegram sin conectarse a Telegram."""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine
from telegram.error import BadRequest, NetworkError

from aplicacion.acciones.registro import CodigoAccion
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorIdentidadMensajeriaNoAutorizada
from aplicacion.esquemas.acciones import (
    ResultadoAccionMultipleRespuesta,
    ResultadoAccionRespuesta,
    ResultadoServidorAccionMultiple,
    SeleccionServidores,
    SolicitudEjecucionAccion,
)
from aplicacion.esquemas.archivos import (
    CargaArchivoRespuesta,
    DescargaArchivo,
    InformacionArchivoRespuesta,
)
from aplicacion.esquemas.despliegues import (
    AplicacionAdministradaRespuesta,
    DespliegueAplicacionRespuesta,
    EstadoAplicacionRespuesta,
)
from aplicacion.esquemas.inventario import ServidorResumen
from aplicacion.interfaces.telegram.bot import (
    CLAVE_CONFIRMACION_REINICIO,
    CLAVE_SELECCION_SERVIDORES,
    CLAVE_SERVIDOR_SELECCIONADO,
    COMANDOS_TELEGRAM,
    InterfazTelegram,
    crear_aplicacion_telegram,
)
from aplicacion.modelos.enumeraciones import EstadoDespliegue, SistemaOperativo
from aplicacion.servicios.gestor_telegram import GestorTelegram


@dataclass
class MensajeSimulado:
    """Captura respuestas sin usar la red de Telegram."""

    respuestas: list[tuple[str, object | None]] = field(default_factory=list)
    documentos: list[tuple[bytes, str]] = field(default_factory=list)
    reply_to_message: object | None = None
    message_id: int = 1
    text: str | None = None
    borrado: bool = False

    async def reply_text(self, texto: str, reply_markup: object | None = None) -> SimpleNamespace:
        self.respuestas.append((texto, reply_markup))
        return SimpleNamespace(message_id=self.message_id + len(self.respuestas))

    async def delete(self) -> None:
        self.borrado = True

    async def reply_document(
        self,
        document: object,
        filename: str,
        caption: str,
    ) -> None:
        self.documentos.append((document.read(), filename))


@dataclass
class ArchivoTelegramSimulado:
    contenido: bytes

    async def download_as_bytearray(self) -> bytearray:
        return bytearray(self.contenido)


@dataclass
class DocumentoTelegramSimulado:
    contenido: bytes

    @property
    def file_size(self) -> int:
        return len(self.contenido)

    async def get_file(self) -> ArchivoTelegramSimulado:
        return ArchivoTelegramSimulado(self.contenido)


@dataclass
class ConsultaBotonSimulada:
    """Representa una pulsación de botón ya recibida."""

    data: str
    respondida: bool = False
    ediciones: list[tuple[str, object]] = field(default_factory=list)

    async def answer(self) -> None:
        self.respondida = True

    async def edit_message_text(self, texto: str, reply_markup: object) -> None:
        self.ediciones.append((texto, reply_markup))


def _actualizacion(
    mensaje: MensajeSimulado,
    *,
    id_usuario: int = 123_456,
    id_actualizacion: int = 900,
    tipo_conversacion: str = "private",
    consulta: ConsultaBotonSimulada | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        update_id=id_actualizacion,
        effective_user=SimpleNamespace(id=id_usuario),
        effective_chat=SimpleNamespace(type=tipo_conversacion, id=id_usuario),
        effective_message=mensaje,
        callback_query=consulta,
    )


def _contexto(*argumentos: str) -> SimpleNamespace:
    return SimpleNamespace(args=list(argumentos), user_data={}, error=None)


def _crear_valor_token_pruebas() -> str:
    return "123456789:" + "TokenDemostrativoSoloParaPruebas_12345"


@pytest.fixture
def configuracion_telegram() -> Configuracion:
    return Configuracion(
        nombre_base_datos="hermes_pruebas",
        usuario_base_datos="usuario_pruebas",
        contrasena_base_datos="contrasena_pruebas",
        telegram_habilitado=True,
        token_telegram=_crear_valor_token_pruebas(),
    )


@pytest.fixture
def interfaz_telegram(
    configuracion_telegram: Configuracion,
) -> tuple[InterfazTelegram, AsyncMock]:
    gestor = AsyncMock(spec=GestorTelegram)
    motor = AsyncMock(spec=AsyncEngine)
    return InterfazTelegram(gestor, configuracion_telegram, motor), gestor


def _servidor() -> ServidorResumen:
    return ServidorResumen(
        id_servidor=7,
        nombre="ubuntu-laboratorio",
        direccion="127.0.0.1",
        puerto_ssh=22,
        sistema_operativo=SistemaOperativo.LINUX,
        activo=True,
    )


def _resultado(codigo: CodigoAccion) -> ResultadoAccionRespuesta:
    datos: dict[str, object]
    if codigo is CodigoAccion.OBTENER_IDENTIDAD:
        datos = {"usuario": "operador", "nombre_equipo": "ubuntu-laboratorio"}
    elif codigo is CodigoAccion.CONSULTAR_PROCESO:
        datos = {"id_proceso": 1, "nombre_proceso": "systemd"}
    elif codigo is CodigoAccion.OBTENER_DIAGNOSTICO:
        datos = {
            "estado": "disponible",
            "cpu_porcentaje": 18.12,
            "memoria_porcentaje": 42.0,
            "disco_porcentaje": None,
            "tiempo_actividad_segundos": 90_061,
            "sistema": "Linux",
            "version": "6.8.0-prueba",
            "nombre_equipo": "ubuntu-laboratorio",
        }
    elif codigo in {
        CodigoAccion.CONSULTAR_SERVICIO,
        CodigoAccion.INICIAR_SERVICIO,
        CodigoAccion.DETENER_SERVICIO,
        CodigoAccion.REINICIAR_SERVICIO,
    }:
        acciones = {
            CodigoAccion.CONSULTAR_SERVICIO: "consulta",
            CodigoAccion.INICIAR_SERVICIO: "inicio",
            CodigoAccion.DETENER_SERVICIO: "detencion",
            CodigoAccion.REINICIAR_SERVICIO: "reinicio",
        }
        datos = {
            "nombre_servicio": "ssh.service",
            "estado": "activo",
            "estado_nativo": "active",
            "inicio_automatico": True,
            "accion_realizada": acciones[codigo],
        }
    elif codigo is CodigoAccion.LISTAR_USUARIOS_SISTEMA:
        datos = {
            "usuarios": [
                {
                    "nombre_usuario": "usuario_01",
                    "identificador": "1001",
                    "estado": "habilitado",
                    "cuenta_protegida": False,
                    "grupos": ["operadores"],
                }
            ],
            "total_usuarios": 1,
        }
    elif codigo in {
        CodigoAccion.CREAR_USUARIO_SISTEMA,
        CodigoAccion.CAMBIAR_GRUPO_USUARIO_SISTEMA,
        CodigoAccion.BLOQUEAR_USUARIO_SISTEMA,
        CodigoAccion.DESBLOQUEAR_USUARIO_SISTEMA,
        CodigoAccion.ELIMINAR_USUARIO_SISTEMA,
    }:
        datos = {
            "nombre_usuario": "usuario_01",
            "estado": "deshabilitado",
            "cuenta_protegida": False,
            "nombre_grupo": None,
            "operacion_grupo": None,
            "accion_realizada": "creacion",
        }
    else:
        datos = {"reinicio_programado": True, "demora_segundos": 60}
    return ResultadoAccionRespuesta(
        id_servidor=7,
        nombre_servidor="ubuntu-laboratorio",
        sistema_operativo=SistemaOperativo.LINUX,
        accion=codigo,
        datos=datos,
        duracion_ms=12.5,
    )


def _resultado_multiple(codigo: CodigoAccion) -> ResultadoAccionMultipleRespuesta:
    return ResultadoAccionMultipleRespuesta(
        accion=codigo,
        estado="completada_con_errores",
        total_servidores=2,
        servidores_completados=1,
        servidores_fallidos=1,
        duracion_ms=25,
        resultados=[
            ResultadoServidorAccionMultiple(
                id_servidor=7,
                nombre_servidor="ubuntu-laboratorio",
                sistema_operativo=SistemaOperativo.LINUX,
                estado="completada",
                datos={"usuario": "operador", "nombre_equipo": "ubuntu-laboratorio"},
                duracion_ms=12,
            ),
            ResultadoServidorAccionMultiple(
                id_servidor=8,
                nombre_servidor="windows-desconectado",
                sistema_operativo=SistemaOperativo.WINDOWS_SERVER,
                estado="error",
                codigo_error="servidor_ssh_no_disponible",
                mensaje_error="El servidor no está disponible mediante SSH.",
                duracion_ms=13,
            ),
        ],
    )


def _aplicacion_administrada() -> AplicacionAdministradaRespuesta:
    ahora = datetime.now(UTC)
    return AplicacionAdministradaRespuesta(
        id_aplicacion_administrada=12,
        id_servidor=7,
        id_plantilla_despliegue=4,
        nombre="api-hermes",
        descripcion="Aplicación del laboratorio",
        version_actual="1.0.0",
        activo=True,
        creado_en=ahora,
        actualizado_en=ahora,
    )


def _despliegue(
    estado: EstadoDespliegue,
    *,
    version: str,
    version_anterior: str | None,
) -> DespliegueAplicacionRespuesta:
    ahora = datetime.now(UTC)
    return DespliegueAplicacionRespuesta(
        id_despliegue_aplicacion=41,
        id_aplicacion_administrada=12,
        nombre_usuario="administrador",
        version=version,
        version_anterior=version_anterior,
        hash_sha256="a" * 64,
        estado=estado,
        detalle_resultado="Operación completada.",
        iniciado_en=ahora,
        finalizado_en=ahora,
        revertido_en=ahora if estado is EstadoDespliegue.REVERTIDO else None,
    )


@pytest.mark.asyncio
async def test_telegram_consulta_despliega_y_revierte_aplicacion_con_confirmacion(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.consultar_aplicaciones.return_value = [_aplicacion_administrada()]
    gestor.consultar_estado_aplicacion.return_value = EstadoAplicacionRespuesta(
        id_aplicacion_administrada=12,
        nombre_aplicacion="api-hermes",
        nombre_servidor="ubuntu-laboratorio",
        sistema_operativo=SistemaOperativo.LINUX,
        version_actual="1.0.0",
        estado="operativa",
        archivo_disponible=True,
        integridad_verificada=True,
        servicio="api-hermes.service",
        estado_servicio="activo",
    )
    gestor.comprobar_despliegue.return_value = _aplicacion_administrada()
    gestor.desplegar_aplicacion.return_value = _despliegue(
        EstadoDespliegue.COMPLETADO,
        version="2.0.0",
        version_anterior="1.0.0",
    )
    gestor.comprobar_reversion_despliegue.return_value = _aplicacion_administrada()
    gestor.revertir_despliegue.return_value = _despliegue(
        EstadoDespliegue.REVERTIDO,
        version="2.0.0",
        version_anterior="1.0.0",
    )
    mensaje = MensajeSimulado()
    contexto = _contexto()

    await interfaz.mostrar_aplicaciones(_actualizacion(mensaje), contexto)
    assert "12 · api-hermes · servidor 7 · 1.0.0" in mensaje.respuestas[-1][0]

    contexto.args = ["12"]
    await interfaz.consultar_estado_aplicacion(_actualizacion(mensaje), contexto)
    assert "Estado: operativa" in mensaje.respuestas[-1][0]
    assert "Integridad: verificada" in mensaje.respuestas[-1][0]

    contexto.args = ["12", "2.0.0", "/srv/hermes/artefactos/api-2.bin"]
    await interfaz.solicitar_despliegue(_actualizacion(mensaje), contexto)
    teclado = mensaje.respuestas[-1][1]
    codigo = teclado.inline_keyboard[0][0].callback_data
    consulta = ConsultaBotonSimulada(codigo)
    await interfaz.resolver_confirmacion_despliegue(
        _actualizacion(mensaje, consulta=consulta), contexto
    )
    assert consulta.respondida is True
    datos = gestor.desplegar_aplicacion.await_args.args[3]
    assert datos.confirmar is True
    assert "Despliegue completado" in mensaje.respuestas[-1][0]

    contexto.args = ["12", "41"]
    await interfaz.solicitar_reversion_despliegue(_actualizacion(mensaje), contexto)
    teclado = mensaje.respuestas[-1][1]
    codigo = teclado.inline_keyboard[0][0].callback_data
    await interfaz.resolver_confirmacion_despliegue(
        _actualizacion(mensaje, consulta=ConsultaBotonSimulada(codigo)), contexto
    )
    gestor.revertir_despliegue.assert_awaited_once_with(123_456, 900, 12, 41)
    assert "Reversión completada" in mensaje.respuestas[-1][0]


async def test_menu_proceso_pagina_y_conserva_la_vps_original(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.listar_opciones_remotas.return_value = [f"{pid} proceso-{pid}" for pid in range(1, 12)]
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.CONSULTAR_PROCESO)
    mensaje = MensajeSimulado()
    contexto = _contexto()
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[7])
    await interfaz.consultar_proceso(_actualizacion(mensaje), contexto)
    _, teclado = mensaje.respuestas[-1]
    avanzar = ConsultaBotonSimulada(teclado.inline_keyboard[-2][0].callback_data)
    await interfaz.resolver_menu(_actualizacion(mensaje, consulta=avanzar), contexto)
    titulo, segunda = avanzar.ediciones[-1]
    assert "Página 2 de 2" in titulo
    assert "proceso-9" in segunda.inline_keyboard[0][0].text

    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[8])
    elegir = ConsultaBotonSimulada(segunda.inline_keyboard[0][0].callback_data)
    await interfaz.resolver_menu(_actualizacion(mensaje, consulta=elegir), contexto)
    await interfaz.resolver_menu(_actualizacion(mensaje, consulta=elegir), contexto)
    gestor.ejecutar_accion.assert_awaited_once_with(
        123_456, 900, 7, "consultar_proceso", SolicitudEjecucionAccion(parametros={"id_proceso": 9})
    )


async def test_menu_despliegue_pide_version_y_ruta_sin_id(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    aplicacion = _aplicacion_administrada()
    gestor.consultar_aplicaciones.return_value = [
        SimpleNamespace(**aplicacion.model_dump(), nombre_servidor="VPS1")
    ]
    gestor.comprobar_despliegue.return_value = aplicacion
    mensaje = MensajeSimulado(message_id=51)
    contexto = _contexto()
    await interfaz.solicitar_despliegue(_actualizacion(mensaje), contexto)
    boton = mensaje.respuestas[-1][1].inline_keyboard[0][0]
    assert "VPS1" in boton.text
    await interfaz.resolver_menu(
        _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton.callback_data)), contexto
    )
    respuesta = MensajeSimulado(
        text="2.0.0 /srv/hermes/artefactos/api con espacios.bin",
        reply_to_message=SimpleNamespace(message_id=53),
    )
    await interfaz.recibir_datos_despliegue(_actualizacion(respuesta), contexto)
    assert gestor.comprobar_despliegue.await_args.args[2] == 12
    assert gestor.comprobar_despliegue.await_args.args[3].ruta_artefacto.endswith(
        "api con espacios.bin"
    )
    assert "Confirmar" in respuesta.respuestas[-1][1].inline_keyboard[0][0].text
    gestor.desplegar_aplicacion.assert_not_awaited()


async def test_menu_reversion_elige_despliegue_y_pide_confirmacion(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    aplicacion = _aplicacion_administrada()
    gestor.consultar_aplicaciones.return_value = [
        SimpleNamespace(**aplicacion.model_dump(), nombre_servidor="VPS1")
    ]
    gestor.consultar_despliegues_revertibles.return_value = [
        _despliegue(EstadoDespliegue.COMPLETADO, version="2.0.0", version_anterior="1.0.0")
    ]
    gestor.comprobar_reversion_despliegue.return_value = aplicacion
    mensaje = MensajeSimulado()
    contexto = _contexto()
    await interfaz.solicitar_reversion_despliegue(_actualizacion(mensaje), contexto)
    for texto in ("VPS1", "2.0.0 → 1.0.0"):
        boton = mensaje.respuestas[-1][1].inline_keyboard[0][0]
        assert texto in boton.text
        await interfaz.resolver_menu(
            _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton.callback_data)), contexto
        )
    gestor.comprobar_reversion_despliegue.assert_awaited_once_with(123_456, 900, 12, 41)
    assert "Confirmar" in mensaje.respuestas[-1][1].inline_keyboard[0][0].text
    gestor.revertir_despliegue.assert_not_awaited()


async def test_menu_servicio_fija_destino_y_no_ejecuta_sin_confirmar(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.consultar_servidores.return_value = [_servidor()]
    gestor.listar_opciones_remotas.return_value = ["nginx.service", "dato inválido"]
    gestor.comprobar_accion_sensible.return_value = _servidor()
    mensaje = MensajeSimulado()
    contexto = _contexto()
    await interfaz.reiniciar_servicio(_actualizacion(mensaje), contexto)
    for texto in ("ubuntu-laboratorio", "nginx.service"):
        boton = mensaje.respuestas[-1][1].inline_keyboard[0][0]
        assert texto in boton.text
        await interfaz.resolver_menu(
            _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton.callback_data)), contexto
        )
    gestor.comprobar_accion_sensible.assert_awaited_once_with(
        123_456,
        900,
        7,
        "reiniciar_servicio",
        SolicitudEjecucionAccion(parametros={"nombre_servicio": "nginx.service"}),
    )
    gestor.ejecutar_accion.assert_not_awaited()


async def test_menu_grupo_local_usa_cuenta_y_grupo_de_la_misma_vps(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.LISTAR_USUARIOS_SISTEMA)
    gestor.comprobar_accion_sensible.return_value = _servidor()
    mensaje = MensajeSimulado()
    contexto = _contexto()
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[7])
    await interfaz.quitar_usuario_grupo(_actualizacion(mensaje), contexto)
    for texto in ("usuario_01", "operadores"):
        boton = mensaje.respuestas[-1][1].inline_keyboard[0][0]
        assert texto in boton.text
        await interfaz.resolver_menu(
            _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton.callback_data)), contexto
        )
    llamada = gestor.comprobar_accion_sensible.await_args.args
    assert llamada[2:4] == (7, "cambiar_grupo_usuario_sistema")
    assert llamada[4].parametros == {
        "nombre_usuario": "usuario_01",
        "nombre_grupo": "operadores",
        "operacion_grupo": "quitar",
        "autorizar_cuenta_protegida": False,
    }
    assert "Confirmar" in mensaje.respuestas[-1][1].inline_keyboard[0][0].text
    assert gestor.ejecutar_accion.await_count == 1


@pytest.mark.asyncio
async def test_consulta_descarga_y_carga_archivo_sin_sobrescribir(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.consultar_informacion_archivo.return_value = InformacionArchivoRespuesta(
        id_servidor=7,
        nombre_servidor="ubuntu-laboratorio",
        ruta_remota="/srv/hermes/intercambio/prueba.txt",
        nombre_archivo="prueba.txt",
        tipo="archivo",
        tamano_bytes=9,
        modificado_en=datetime.now(UTC),
    )
    gestor.descargar_archivo.return_value = DescargaArchivo(
        "prueba.txt", b"contenido", "/srv/hermes/intercambio/prueba.txt"
    )
    gestor.cargar_archivo.return_value = CargaArchivoRespuesta(
        id_servidor=7,
        nombre_servidor="ubuntu-laboratorio",
        ruta_remota="/srv/hermes/intercambio/nuevo.txt",
        tamano_bytes=5,
        sobrescrito=False,
    )
    mensaje = MensajeSimulado()
    contexto = _contexto("/srv/hermes/intercambio/prueba.txt")
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[7])
    actualizacion = _actualizacion(mensaje)

    await interfaz.consultar_archivo(actualizacion, contexto)
    await interfaz.descargar_archivo(actualizacion, contexto)

    mensaje.reply_to_message = SimpleNamespace(document=DocumentoTelegramSimulado(b"nuevo"))
    contexto.args = ["/srv/hermes/intercambio/nuevo.txt"]
    await interfaz.cargar_archivo(actualizacion, contexto)

    assert "Tamaño: 9 bytes" in mensaje.respuestas[0][0]
    assert mensaje.documentos == [(b"contenido", "prueba.txt")]
    assert "No se sobrescribió" in mensaje.respuestas[-1][0]
    gestor.cargar_archivo.assert_awaited_once_with(
        123_456,
        900,
        7,
        "/srv/hermes/intercambio/nuevo.txt",
        b"nuevo",
    )


@pytest.mark.asyncio
async def test_rechaza_identidad_no_vinculada_e_informa_su_identificador(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.side_effect = ErrorIdentidadMensajeriaNoAutorizada()
    mensaje = MensajeSimulado()

    await interfaz.iniciar(_actualizacion(mensaje), _contexto())

    assert "Acceso denegado" in mensaje.respuestas[0][0]
    assert "123456" in mensaje.respuestas[0][0]
    gestor.consultar_servidores.assert_not_awaited()
    gestor.ejecutar_accion.assert_not_awaited()


@pytest.mark.asyncio
async def test_rechaza_conversaciones_no_privadas(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    mensaje = MensajeSimulado()

    await interfaz.mostrar_ayuda(
        _actualizacion(mensaje, tipo_conversacion="group"),
        _contexto(),
    )

    assert "solo atiende conversaciones privadas" in mensaje.respuestas[0][0]
    gestor.comprobar_acceso.assert_not_awaited()


async def test_limpiar_borra_los_mensajes_recientes_del_chat_privado(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado(message_id=250)
    contexto = _contexto()
    contexto.bot = SimpleNamespace(delete_messages=AsyncMock(return_value=True))

    await interfaz.limpiar_chat(_actualizacion(mensaje), contexto)

    contexto.bot.delete_messages.assert_awaited_once_with(
        chat_id=123_456, message_ids=list(range(250, 150, -1))
    )
    assert not mensaje.respuestas


async def test_limpiar_conserva_los_mensajes_que_telegram_protege(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    eliminados = []

    async def borrar(*, chat_id, message_ids):
        assert chat_id == 123_456
        if 1 in message_ids:
            raise BadRequest("Message can't be deleted for everyone")
        eliminados.extend(message_ids)
        return True

    mensaje = MensajeSimulado(message_id=5)
    contexto = _contexto()
    contexto.bot = SimpleNamespace(delete_messages=borrar)
    await interfaz.limpiar_chat(_actualizacion(mensaje), contexto)

    assert eliminados == [5, 4, 3, 2]
    assert not mensaje.respuestas


async def test_limpiar_requiere_chat_privado_y_comando_sin_argumentos(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado(message_id=10)
    contexto = _contexto()
    contexto.bot = SimpleNamespace(delete_messages=AsyncMock())

    await interfaz.limpiar_chat(_actualizacion(mensaje, tipo_conversacion="group"), contexto)
    assert "conversaciones privadas" in mensaje.respuestas[-1][0]
    gestor.comprobar_acceso.assert_not_awaited()

    contexto.args = ["10"]
    await interfaz.limpiar_chat(_actualizacion(mensaje), contexto)
    assert "sin argumentos" in mensaje.respuestas[-1][0]
    contexto.bot.delete_messages.assert_not_awaited()


async def test_limpiar_avisa_si_telegram_no_responde(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado(message_id=10)
    contexto = _contexto()
    contexto.bot = SimpleNamespace(delete_messages=AsyncMock(side_effect=NetworkError("red")))

    await interfaz.limpiar_chat(_actualizacion(mensaje), contexto)

    assert "no pudo completar" in mensaje.respuestas[-1][0]


async def test_alta_simple_telegram_confirma_host_y_consume_la_contrasena(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    alta = SimpleNamespace(
        conocida=False, datos=SimpleNamespace(nombre="VPS1", huella_clave_host="SHA256:huella")
    )
    gestor.iniciar_registro.return_value = alta
    gestor.finalizar_registro.return_value = _servidor()
    mensaje = MensajeSimulado(message_id=10)
    contexto = _contexto("VPS1", "192.0.2.10", "22", "operador")

    await interfaz.registrar_servidor(_actualizacion(mensaje), contexto)
    texto, teclado = mensaje.respuestas[-1]
    assert "SHA256:huella" in texto
    codigo = teclado.inline_keyboard[0][0].callback_data
    await interfaz.confirmar_host(
        _actualizacion(mensaje, consulta=ConsultaBotonSimulada(codigo)), contexto
    )
    assert "contraseña SSH de VPS1" in mensaje.respuestas[-1][0]

    respuesta = MensajeSimulado(
        text="clave con espacios",
        reply_to_message=SimpleNamespace(message_id=12),
    )
    await interfaz.recibir_contrasena_ssh(_actualizacion(respuesta), contexto)
    await interfaz.recibir_contrasena_ssh(_actualizacion(respuesta), contexto)
    assert respuesta.borrado
    gestor.finalizar_registro.assert_awaited_once_with(123_456, 900, alta, "clave con espacios")
    assert all("clave con espacios" not in texto for texto, _ in respuesta.respuestas)


@pytest.mark.asyncio
async def test_lista_selecciona_y_ejecuta_identidad(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.consultar_servidores.return_value = [_servidor()]
    gestor.consultar_servidor.return_value = _servidor()
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.OBTENER_IDENTIDAD)
    mensaje = MensajeSimulado()
    actualizacion = _actualizacion(mensaje)
    contexto = _contexto()

    await interfaz.mostrar_servidores(actualizacion, contexto)
    teclado = mensaje.respuestas[-1][1]
    assert teclado.inline_keyboard[0][0].callback_data == "seleccionar:7"

    contexto.args = ["7"]
    await interfaz.seleccionar_por_comando(actualizacion, contexto)
    assert contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] == 7

    await interfaz.obtener_identidad(actualizacion, contexto)
    assert "Usuario remoto: operador" in mensaje.respuestas[-1][0]
    datos = gestor.ejecutar_accion.await_args.args[4]
    assert datos.parametros == {}
    assert datos.confirmar is False


@pytest.mark.asyncio
async def test_selecciona_grupo_y_consolida_resultados_individuales(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_seleccion_multiple.return_value = 2
    gestor.ejecutar_accion_multiple.return_value = _resultado_multiple(
        CodigoAccion.OBTENER_IDENTIDAD
    )
    mensaje = MensajeSimulado()
    contexto = _contexto("12")

    await interfaz.seleccionar_grupo_por_comando(_actualizacion(mensaje), contexto)

    seleccion = contexto.user_data[CLAVE_SELECCION_SERVIDORES]
    assert seleccion.id_grupo == 12
    assert CLAVE_SERVIDOR_SELECCIONADO not in contexto.user_data

    await interfaz.obtener_identidad(_actualizacion(mensaje), contexto)

    textos = "\n".join(texto for texto, _ in mensaje.respuestas)
    assert "Completados: 1" in textos
    assert "ubuntu-laboratorio: completada" in textos
    assert "windows-desconectado: El servidor no está disponible" in textos
    solicitud = gestor.ejecutar_accion_multiple.await_args.args[3]
    assert solicitud.seleccion.id_grupo == 12
    gestor.ejecutar_accion.assert_not_awaited()


@pytest.mark.asyncio
async def test_selecciona_todos_sin_aceptar_argumentos(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_seleccion_multiple.return_value = 4
    mensaje = MensajeSimulado()
    contexto = _contexto()

    await interfaz.seleccionar_todos(_actualizacion(mensaje), contexto)

    seleccion = contexto.user_data[CLAVE_SELECCION_SERVIDORES]
    assert seleccion.todos is True
    assert "todos los servidores activos (4)" in mensaje.respuestas[-1][0]

    await interfaz.seleccionar_todos(_actualizacion(mensaje), _contexto("adicional"))
    assert mensaje.respuestas[-1][0] == "Uso correcto: /seleccionar_todos."
    assert gestor.comprobar_seleccion_multiple.await_count == 1


@pytest.mark.asyncio
async def test_muestra_diagnostico_uniforme_y_metricas_no_disponibles(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.OBTENER_DIAGNOSTICO)
    mensaje = MensajeSimulado()
    contexto = _contexto()
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.obtener_diagnostico(_actualizacion(mensaje), contexto)

    texto = mensaje.respuestas[-1][0]
    assert "Estado: Disponible" in texto
    assert "CPU: 18.12 %" in texto
    assert "RAM: 42.00 %" in texto
    assert "Disco: No disponible" in texto
    assert "Tiempo de actividad: 1 d, 1 h, 1 min" in texto
    assert gestor.ejecutar_accion.await_args.args[3] == "obtener_diagnostico"


@pytest.mark.asyncio
async def test_rechaza_identificador_de_proceso_con_texto(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado()

    await interfaz.consultar_proceso(_actualizacion(mensaje), _contexto("1;id"))

    assert mensaje.respuestas[-1][0] == "Uso correcto: /proceso <id>."
    gestor.ejecutar_accion.assert_not_awaited()

    await interfaz.consultar_proceso(_actualizacion(mensaje), _contexto("9" * 5_000))
    assert mensaje.respuestas[-1][0] == "Uso correcto: /proceso <id>."
    gestor.ejecutar_accion.assert_not_awaited()


@pytest.mark.asyncio
async def test_reinicio_exige_boton_de_confirmacion_de_un_solo_uso(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.REINICIAR_SERVIDOR)
    mensaje = MensajeSimulado()
    contexto = _contexto()
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.solicitar_reinicio(_actualizacion(mensaje), contexto)

    assert CLAVE_CONFIRMACION_REINICIO in contexto.user_data
    teclado = mensaje.respuestas[-1][1]
    datos_boton = teclado.inline_keyboard[0][0].callback_data
    consulta = ConsultaBotonSimulada(datos_boton)
    await interfaz.resolver_reinicio(
        _actualizacion(mensaje, id_actualizacion=901, consulta=consulta),
        contexto,
    )

    assert consulta.respondida is True
    assert CLAVE_CONFIRMACION_REINICIO not in contexto.user_data
    solicitud = gestor.ejecutar_accion.await_args.args[4]
    assert solicitud.confirmar is True
    assert "Reinicio programado" in mensaje.respuestas[-1][0]

    await interfaz.resolver_reinicio(
        _actualizacion(
            mensaje,
            id_actualizacion=902,
            consulta=ConsultaBotonSimulada(datos_boton),
        ),
        contexto,
    )
    assert "no es válida o ha caducado" in mensaje.respuestas[-1][0]
    assert gestor.ejecutar_accion.await_count == 1


@pytest.mark.asyncio
async def test_consulta_servicio_y_muestra_estado_normalizado(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.CONSULTAR_SERVICIO)
    mensaje = MensajeSimulado()
    contexto = _contexto("ssh.service")
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.consultar_servicio(_actualizacion(mensaje), contexto)

    texto = mensaje.respuestas[-1][0]
    assert "Servicio: ssh.service" in texto
    assert "Estado del servicio: Activo" in texto
    assert "Inicio automático: Sí" in texto
    solicitud = gestor.ejecutar_accion.await_args.args[4]
    assert solicitud.parametros == {"nombre_servicio": "ssh.service"}
    assert solicitud.confirmar is False


@pytest.mark.asyncio
async def test_gestion_servicio_exige_confirmacion_ligada_y_de_un_solo_uso(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.REINICIAR_SERVICIO)
    mensaje = MensajeSimulado()
    contexto = _contexto("ssh.service")
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.reiniciar_servicio(_actualizacion(mensaje), contexto)

    teclado = mensaje.respuestas[-1][1]
    datos_boton = teclado.inline_keyboard[0][0].callback_data
    assert datos_boton.startswith("accion:confirmar:")
    consulta = ConsultaBotonSimulada(datos_boton)
    await interfaz.resolver_accion_sensible(
        _actualizacion(mensaje, id_actualizacion=903, consulta=consulta),
        contexto,
    )

    assert consulta.respondida is True
    solicitud = gestor.ejecutar_accion.await_args.args[4]
    assert solicitud.parametros == {"nombre_servicio": "ssh.service"}
    assert solicitud.confirmar is True
    assert "Operación: Reinicio" in mensaje.respuestas[-1][0]

    await interfaz.resolver_accion_sensible(
        _actualizacion(
            mensaje,
            id_actualizacion=904,
            consulta=ConsultaBotonSimulada(datos_boton),
        ),
        contexto,
    )
    assert "no es válida o ha caducado" in mensaje.respuestas[-1][0]
    assert gestor.ejecutar_accion.await_count == 1


@pytest.mark.asyncio
async def test_confirmacion_multiple_fija_destinos_antes_de_ejecutar(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible_multiple.return_value = (
        SeleccionServidores(ids_servidores=[7, 8]),
        2,
    )
    gestor.ejecutar_accion_multiple.return_value = _resultado_multiple(
        CodigoAccion.REINICIAR_SERVICIO
    )
    mensaje = MensajeSimulado()
    contexto = _contexto("ssh.service")
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(id_grupo=12)

    await interfaz.reiniciar_servicio(_actualizacion(mensaje), contexto)

    assert "2 servidores" in mensaje.respuestas[-1][0]
    assert "destinos ya quedaron fijados" in mensaje.respuestas[-1][0]
    datos_boton = mensaje.respuestas[-1][1].inline_keyboard[0][0].callback_data
    await interfaz.resolver_accion_sensible(
        _actualizacion(
            mensaje,
            id_actualizacion=905,
            consulta=ConsultaBotonSimulada(datos_boton),
        ),
        contexto,
    )

    solicitud = gestor.ejecutar_accion_multiple.await_args.args[3]
    assert solicitud.seleccion.ids_servidores == [7, 8]
    assert solicitud.confirmar is True


@pytest.mark.asyncio
async def test_rechaza_sintaxis_de_servicio_antes_de_crear_confirmacion(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado()

    await interfaz.detener_servicio(_actualizacion(mensaje), _contexto("a.service", "b.service"))

    assert mensaje.respuestas[-1][0] == "Uso correcto: /detener_servicio <nombre>."
    gestor.comprobar_accion_sensible.assert_not_awaited()


@pytest.mark.asyncio
async def test_lista_usuarios_locales_con_estado_y_grupos(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.LISTAR_USUARIOS_SISTEMA)
    mensaje = MensajeSimulado()
    contexto = _contexto()
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.mostrar_usuarios_sistema(_actualizacion(mensaje), contexto)

    texto = mensaje.respuestas[-1][0]
    assert "Usuarios del servidor: ubuntu-laboratorio" in texto
    assert "usuario_01 · id 1001 · habilitado" in texto
    assert "Grupos: operadores" in texto
    assert gestor.ejecutar_accion.await_args.args[3] == "listar_usuarios_sistema"


@pytest.mark.asyncio
async def test_creacion_usuario_no_recibe_contrasena_y_exige_confirmacion(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.CREAR_USUARIO_SISTEMA)
    mensaje = MensajeSimulado()
    contexto = _contexto("usuario_01", "Usuario", "de", "prueba")
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.crear_usuario_sistema(_actualizacion(mensaje), contexto)

    solicitud_previa = gestor.comprobar_accion_sensible.await_args.args[4]
    assert solicitud_previa.parametros == {
        "nombre_usuario": "usuario_01",
        "nombre_mostrar": "Usuario de prueba",
    }
    assert "contrasena" not in solicitud_previa.parametros
    datos_boton = mensaje.respuestas[-1][1].inline_keyboard[0][0].callback_data
    await interfaz.resolver_accion_sensible(
        _actualizacion(
            mensaje,
            id_actualizacion=906,
            consulta=ConsultaBotonSimulada(datos_boton),
        ),
        contexto,
    )

    solicitud_final = gestor.ejecutar_accion.await_args.args[4]
    assert solicitud_final.confirmar is True
    assert "Cuenta: usuario_01" in mensaje.respuestas[-1][0]


@pytest.mark.asyncio
async def test_grupo_con_espacios_se_envia_sin_habilitar_cuentas_protegidas(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    contexto = _contexto("usuario_01", "soporte", "local")
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await interfaz.agregar_usuario_grupo(_actualizacion(MensajeSimulado()), contexto)

    solicitud = gestor.comprobar_accion_sensible.await_args.args[4]
    assert solicitud.parametros == {
        "nombre_usuario": "usuario_01",
        "nombre_grupo": "soporte local",
        "operacion_grupo": "agregar",
        "autorizar_cuenta_protegida": False,
    }


@pytest.mark.parametrize(
    "metodo,argumentos,codigo,datos",
    [
        (
            "iniciar_servicio",
            ["hermes-prueba.service"],
            CodigoAccion.INICIAR_SERVICIO,
            {
                "nombre_servicio": "hermes-prueba.service",
                "estado": "activo",
                "estado_nativo": "active",
                "inicio_automatico": False,
                "accion_realizada": "inicio",
            },
        ),
        (
            "detener_servicio",
            ["hermes-prueba.service"],
            CodigoAccion.DETENER_SERVICIO,
            {
                "nombre_servicio": "hermes-prueba.service",
                "estado": "inactivo",
                "estado_nativo": "inactive",
                "inicio_automatico": False,
                "accion_realizada": "detencion",
            },
        ),
        (
            "reiniciar_servicio",
            ["hermes-prueba.service"],
            CodigoAccion.REINICIAR_SERVICIO,
            {
                "nombre_servicio": "hermes-prueba.service",
                "estado": "activo",
                "estado_nativo": "active",
                "inicio_automatico": False,
                "accion_realizada": "reinicio",
            },
        ),
        (
            "crear_usuario_sistema",
            ["hermes_prueba"],
            CodigoAccion.CREAR_USUARIO_SISTEMA,
            {"estado": "deshabilitado", "accion_realizada": "creacion"},
        ),
        (
            "agregar_usuario_grupo",
            ["hermes_prueba", "operadores"],
            CodigoAccion.CAMBIAR_GRUPO_USUARIO_SISTEMA,
            {
                "estado": "actualizado",
                "accion_realizada": "cambio_grupo",
                "nombre_grupo": "operadores",
                "operacion_grupo": "agregar",
            },
        ),
        (
            "quitar_usuario_grupo",
            ["hermes_prueba", "operadores"],
            CodigoAccion.CAMBIAR_GRUPO_USUARIO_SISTEMA,
            {
                "estado": "actualizado",
                "accion_realizada": "cambio_grupo",
                "nombre_grupo": "operadores",
                "operacion_grupo": "quitar",
            },
        ),
        (
            "bloquear_usuario_sistema",
            ["hermes_prueba"],
            CodigoAccion.BLOQUEAR_USUARIO_SISTEMA,
            {"estado": "bloqueado", "accion_realizada": "bloqueo"},
        ),
        (
            "desbloquear_usuario_sistema",
            ["hermes_prueba"],
            CodigoAccion.DESBLOQUEAR_USUARIO_SISTEMA,
            {"estado": "habilitado", "accion_realizada": "desbloqueo"},
        ),
        (
            "eliminar_usuario_sistema",
            ["hermes_prueba"],
            CodigoAccion.ELIMINAR_USUARIO_SISTEMA,
            {"estado": "eliminado", "accion_realizada": "eliminacion"},
        ),
        (
            "solicitar_reinicio",
            [],
            CodigoAccion.REINICIAR_SERVIDOR,
            {"reinicio_programado": True, "demora_segundos": 60},
        ),
    ],
)
async def test_cada_comando_sensible_solo_ejecuta_tras_confirmar_y_no_repite(
    interfaz_telegram, metodo, argumentos, codigo, datos
):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    datos_usuario = {
        "nombre_usuario": "hermes_prueba",
        "cuenta_protegida": False,
        "nombre_grupo": None,
        "operacion_grupo": None,
    }
    gestor.ejecutar_accion.return_value = _resultado(codigo).model_copy(
        update={"datos": {**datos_usuario, **datos}}
    )
    mensaje = MensajeSimulado()
    contexto = _contexto(*argumentos)
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7

    await getattr(interfaz, metodo)(_actualizacion(mensaje), contexto)
    gestor.ejecutar_accion.assert_not_awaited()
    boton = mensaje.respuestas[-1][1].inline_keyboard[0][0].callback_data
    actualizacion = _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton))
    await interfaz.resolver_accion_sensible(actualizacion, contexto)

    assert gestor.ejecutar_accion.await_args.args[3] == codigo.value
    assert gestor.ejecutar_accion.await_args.args[4].confirmar is True
    await interfaz.resolver_accion_sensible(actualizacion, contexto)
    assert gestor.ejecutar_accion.await_count == 1


async def test_cancelar_anula_confirmacion_y_proceso_valido_se_consulta(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    gestor.comprobar_accion_sensible.return_value = _servidor()
    mensaje = MensajeSimulado()
    contexto = _contexto("hermes-prueba.service")
    contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = 7
    await interfaz.iniciar_servicio(_actualizacion(mensaje), contexto)
    boton = mensaje.respuestas[-1][1].inline_keyboard[0][0].callback_data
    await interfaz.cancelar(_actualizacion(mensaje), _contexto_con_datos(contexto))
    await interfaz.resolver_accion_sensible(
        _actualizacion(mensaje, consulta=ConsultaBotonSimulada(boton)), contexto
    )
    gestor.ejecutar_accion.assert_not_awaited()
    contexto.args = ["1"]
    gestor.ejecutar_accion.return_value = _resultado(CodigoAccion.CONSULTAR_PROCESO)
    await interfaz.consultar_proceso(_actualizacion(mensaje), contexto)
    assert gestor.ejecutar_accion.await_args.args[4].parametros == {"id_proceso": 1}
    assert "systemd" in mensaje.respuestas[-1][0]


def _contexto_con_datos(contexto):
    return SimpleNamespace(args=[], user_data=contexto.user_data)


def test_configuracion_protege_y_exige_token_telegram() -> None:
    with pytest.raises(ValidationError):
        Configuracion(
            _env_file=None,
            token_telegram=None,
            nombre_base_datos="hermes_pruebas",
            usuario_base_datos="usuario_pruebas",
            contrasena_base_datos="contrasena_pruebas",
            telegram_habilitado=True,
        )

    valor_token = _crear_valor_token_pruebas()
    configuracion = Configuracion(
        nombre_base_datos="hermes_pruebas",
        usuario_base_datos="usuario_pruebas",
        contrasena_base_datos="contrasena_pruebas",
        telegram_habilitado=True,
        token_telegram=valor_token,
    )
    assert valor_token not in repr(configuracion)

    with pytest.raises(ValidationError):
        Configuracion(
            nombre_base_datos="hermes_pruebas",
            usuario_base_datos="usuario_pruebas",
            contrasena_base_datos="contrasena_pruebas",
            telegram_habilitado=True,
            token_telegram=valor_token + "\nno_valido",
        )


def test_construye_cliente_sin_abrir_la_red(configuracion_telegram: Configuracion) -> None:
    gestor = AsyncMock(spec=GestorTelegram)
    motor = AsyncMock(spec=AsyncEngine)

    aplicacion = crear_aplicacion_telegram(configuracion_telegram, gestor, motor)

    assert aplicacion.bot.token.endswith("12345")
    assert len(aplicacion.handlers[0]) >= 10
    assert any(
        "tutorial" in getattr(manejador, "commands", ()) for manejador in aplicacion.handlers[0]
    )


@pytest.mark.asyncio
async def test_tutorial_entrega_documento_completo_sin_seleccion_y_desde_otro_directorio(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado()
    contenido = (
        files("aplicacion.interfaces.telegram")
        .joinpath("recursos/tutorial_telegram.md")
        .read_bytes()
    )
    monkeypatch.chdir(tmp_path)

    await interfaz.enviar_tutorial(_actualizacion(mensaje), _contexto())

    gestor.comprobar_acceso.assert_awaited_once_with(123_456, 900)
    assert mensaje.documentos == [(contenido, "tutorial_hermes.md")]
    assert len(gestor.mock_calls) == 1
    assert not mensaje.respuestas
    assert "/tutorial" in interfaz._texto_ayuda()


@pytest.mark.asyncio
async def test_tutorial_no_lee_el_recurso_si_el_usuario_no_esta_autorizado(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.side_effect = ErrorIdentidadMensajeriaNoAutorizada()
    recurso = Mock()
    monkeypatch.setattr("aplicacion.interfaces.telegram.bot.files", recurso)
    mensaje = MensajeSimulado()

    await interfaz.enviar_tutorial(_actualizacion(mensaje), _contexto())

    assert not mensaje.documentos
    assert "Acceso denegado" in mensaje.respuestas[-1][0]
    recurso.assert_not_called()


@pytest.mark.asyncio
async def test_tutorial_rechaza_chats_de_grupo(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    mensaje = MensajeSimulado()

    await interfaz.enviar_tutorial(_actualizacion(mensaje, tipo_conversacion="group"), _contexto())

    gestor.comprobar_acceso.assert_not_awaited()
    assert not mensaje.documentos
    assert "conversaciones privadas" in mensaje.respuestas[-1][0]


@pytest.mark.asyncio
async def test_tutorial_no_acepta_rutas_ni_argumentos(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado()

    await interfaz.enviar_tutorial(_actualizacion(mensaje), _contexto(".env"))

    assert not mensaje.documentos
    assert mensaje.respuestas[-1][0] == "Uso correcto: /tutorial."


@pytest.mark.asyncio
async def test_tutorial_informa_si_falta_el_documento_sin_exponer_rutas(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    recurso = Mock()
    recurso.return_value.joinpath.return_value.read_bytes.side_effect = FileNotFoundError(
        "ruta privada"
    )
    monkeypatch.setattr("aplicacion.interfaces.telegram.bot.files", recurso)
    mensaje = MensajeSimulado()

    await interfaz.enviar_tutorial(_actualizacion(mensaje), _contexto())

    assert not mensaje.documentos
    assert (
        mensaje.respuestas[-1][0]
        == "El tutorial no está disponible. Revisa la instalación de Hermes."
    )


def test_tutorial_documenta_todos_los_comandos_del_menu_y_el_alias_start() -> None:
    contenido = (
        files("aplicacion.interfaces.telegram")
        .joinpath("recursos/tutorial_telegram.md")
        .read_text(encoding="utf-8")
    )
    comandos_documentados = re.findall(r"^### /([a-z_]+)\b", contenido, re.MULTILINE)
    comandos_esperados = {comando.command for comando in COMANDOS_TELEGRAM} | {"start"}

    assert set(comandos_documentados) == comandos_esperados
    assert len(comandos_documentados) == len(comandos_esperados)


@pytest.mark.asyncio
async def test_limita_solicitudes_antes_de_consultar_base_datos(
    interfaz_telegram: tuple[InterfazTelegram, AsyncMock],
) -> None:
    interfaz, gestor = interfaz_telegram
    gestor.comprobar_acceso.return_value = "Administrador"
    mensaje = MensajeSimulado()
    actualizacion = _actualizacion(mensaje)

    for _ in range(31):
        await interfaz.mostrar_ayuda(actualizacion, _contexto())

    assert "límite temporal" in mensaje.respuestas[-1][0]
    assert gestor.comprobar_acceso.await_count == 30


async def test_operaciones_ampliadas_telegram_consultan_y_confirman_antes_de_detener(
    interfaz_telegram,
):
    interfaz, gestor = interfaz_telegram
    contexto = _contexto()
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[7])
    gestor.ejecutar_accion.return_value = ResultadoAccionRespuesta(
        id_servidor=7,
        nombre_servidor="laboratorio",
        sistema_operativo=SistemaOperativo.LINUX,
        accion=CodigoAccion.CONSULTAR_RED,
        datos={"fuente": "ss", "registros": ["TCP 127.0.0.1:8000"]},
        duracion_ms=1,
    )
    mensaje = MensajeSimulado(text="/puertos")
    await interfaz.operacion_ampliada(_actualizacion(mensaje), contexto)
    assert "127.0.0.1:8000" in mensaje.respuestas[-1][0]
    assert gestor.ejecutar_accion.await_args.args[3] == "consultar_red"
    gestor.ejecutar_accion.reset_mock()
    gestor.comprobar_accion_sensible.return_value = _servidor()
    mensaje.text = "/detener_proceso 123 identidad-prueba"
    contexto.args = ["123", "identidad-prueba"]
    await interfaz.operacion_ampliada(_actualizacion(mensaje), contexto)
    gestor.ejecutar_accion.assert_not_awaited()
    assert gestor.comprobar_accion_sensible.await_args.args[3] == "detener_proceso"
    assert mensaje.respuestas[-1][1].inline_keyboard[0][0].text == "Confirmar"


async def test_monitoreo_telegram_lista_alertas_y_guarda_politica_del_servidor(interfaz_telegram):
    interfaz, gestor = interfaz_telegram
    contexto = _contexto()
    contexto.user_data[CLAVE_SELECCION_SERVIDORES] = SeleccionServidores(ids_servidores=[7])
    gestor.consultar_monitoreo.return_value = []
    mensaje = MensajeSimulado(text="/alertas")
    await interfaz.operacion_monitoreo(_actualizacion(mensaje), contexto)
    assert "No hay alertas" in mensaje.respuestas[-1][0]
    mensaje.text = "/monitoreo 80 85 90 ssh.service"
    contexto.args = ["80", "85", "90", "ssh.service"]
    await interfaz.operacion_monitoreo(_actualizacion(mensaje), contexto)
    argumentos = gestor.configurar_monitoreo.await_args.args
    assert argumentos[2] == 7 and argumentos[3].umbral_cpu == 80
    assert argumentos[3].servicios_criticos == ["ssh.service"]
