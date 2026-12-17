"""Adaptación de Slack Bolt hacia los casos de uso comunes de Hermes."""

import logging
import re
import secrets
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from hmac import compare_digest
from time import monotonic
from typing import Any
from uuid import uuid4

from pydantic import ValidationError
from slack_bolt.async_app import AsyncApp

from aplicacion.adaptadores.operaciones import ACCIONES_OPERACION
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorHermes, ErrorIdentidadMensajeriaNoAutorizada
from aplicacion.esquemas.acciones import (
    ResultadoAccionMultipleRespuesta,
    ResultadoAccionRespuesta,
    SeleccionServidores,
    SolicitudEjecucionAccion,
    SolicitudEjecucionMultiple,
)
from aplicacion.esquemas.despliegues import SolicitudDespliegue
from aplicacion.interfaces.canal_mensajeria import CanalMensajeria
from aplicacion.interfaces.formateo_usuarios import (
    formatear_listado_usuarios,
    formatear_mutacion_usuario,
)
from aplicacion.interfaces.operaciones import (
    COMANDOS_OPERACION,
    dividir_texto,
    formatear_monitoreo,
    formatear_operacion,
    interpretar_operacion_chat,
    interpretar_umbrales,
    resumir_operacion,
)
from aplicacion.interfaces.registro_servidores import (
    ARGUMENTOS_REGISTRO,
    EJEMPLO_REGISTRO,
    AltaPendiente,
    interpretar_registro,
    interpretar_registro_simple,
)
from aplicacion.interfaces.slack.ia import EstadoIASlack, InterfazIASlack
from aplicacion.modelos.enumeraciones import EstadoAlerta, SistemaOperativo
from aplicacion.servicios.gestor_identidades_mensajeria import (
    construir_identificador_slack,
)
from aplicacion.servicios.gestor_slack import GestorSlack

registrador = logging.getLogger(__name__)
PATRON_IDENTIFICADOR_SLACK = re.compile(r"^[A-Z][A-Z0-9]{1,31}$")
LIMITE_TEXTO_COMANDO_SLACK = 500
LIMITE_TEXTO_IA_SLACK = len("ia ") + 16_000
LIMITE_MENSAJE_SLACK = 35_000
MAX_SOLICITUDES_SLACK_POR_MINUTO = 30
MAX_ESTADOS_SLACK = 5_000
TIEMPO_RETENCION_ESTADO_SEGUNDOS = 3_600
MAX_ID_SERVIDOR = 9_223_372_036_854_775_807
MAX_ID_PROCESO = 4_194_304
PEDIR_CONTRASENA = "Envía /hermes clave_servidor seguido de la contraseña SSH."

ResponderSlack = Callable[..., Awaitable[Any]]


@dataclass(frozen=True, slots=True)
class SolicitudSlack:
    """Identidad y conversación verificadas sintácticamente."""

    identificador_equipo: str
    identificador_usuario: str
    identificador_canal: str
    identificador_solicitud: str

    @property
    def identidad_externa(self) -> str:
        return construir_identificador_slack(
            self.identificador_equipo,
            self.identificador_usuario,
        )


@dataclass(frozen=True, slots=True)
class ConfirmacionSlack:
    """Desafío de un solo uso ligado a destinos ya fijados."""

    seleccion: SeleccionServidores
    codigo_accion: str
    solicitud: SolicitudEjecucionAccion
    codigo_aleatorio: str
    vence_en: float


@dataclass(frozen=True, slots=True)
class ConfirmacionDespliegueSlack:
    """Desafío de despliegue o reversión ligado a una aplicación."""

    operacion: str
    id_aplicacion: int
    id_despliegue: int | None
    solicitud: SolicitudDespliegue | None
    codigo_aleatorio: str
    vence_en: float


@dataclass(slots=True)
class EstadoUsuarioSlack:
    """Estado efímero acotado por espacio de trabajo y usuario."""

    seleccion: SeleccionServidores | None = None
    confirmacion: ConfirmacionSlack | ConfirmacionDespliegueSlack | AltaPendiente | None = None
    alta: AltaPendiente | None = None
    ia: EstadoIASlack = field(default_factory=EstadoIASlack)
    solicitudes_recientes: deque[float] = field(default_factory=deque)
    ultimo_uso: float = field(default_factory=monotonic)


class InterfazSlack(CanalMensajeria):
    """Interpreta `/hermes` y botones sin duplicar lógica administrativa."""

    def __init__(self, gestor: GestorSlack, configuracion: Configuracion) -> None:
        self._gestor = gestor
        self._configuracion = configuracion
        self._aplicacion: AsyncApp | None = None
        self._ia = InterfazIASlack(gestor, configuracion)
        self._estados: dict[str, EstadoUsuarioSlack] = {}

    def crear_aplicacion(self) -> AsyncApp:
        if not self._configuracion.slack_habilitado or self._configuracion.token_bot_slack is None:
            raise RuntimeError("La interfaz Slack no está habilitada en la configuración.")
        aplicacion = AsyncApp(token=self._configuracion.token_bot_slack.get_secret_value())
        self.registrar(aplicacion)
        return aplicacion

    def registrar(self, aplicacion: AsyncApp) -> None:
        """Registra un comando y sus acciones interactivas de alcance cerrado."""

        self._aplicacion = aplicacion
        aplicacion.command("/hermes")(self.recibir_comando)
        aplicacion.action("hermes_confirmar")(self.resolver_confirmacion)
        aplicacion.action("hermes_cancelar")(self.resolver_confirmacion)
        aplicacion.action("hermes_ia")(self.elegir_ia)
        aplicacion.error(self.manejar_error)

    async def cerrar(self) -> None:
        for estado in list(self._estados.values()):
            if estado.ia.activa:
                await estado.ia.detener()

    async def elegir_ia(
        self, ack: ResponderSlack, body: dict[str, Any], respond: ResponderSlack
    ) -> None:
        await ack()
        solicitud = self._extraer_solicitud_accion(body)
        acciones = body.get("actions") if isinstance(body, dict) else None
        accion = acciones[0] if isinstance(acciones, list) and len(acciones) == 1 else None
        if (
            solicitud is None
            or not isinstance(accion, dict)
            or accion.get("action_id") != "hermes_ia"
        ):
            await self._responder(respond, "La selección de IA no es válida.")
            return
        estado = await self._autorizar(solicitud, respond)
        if estado is None or not await self._ia.autorizar(solicitud, respond):
            return
        opcion = accion.get("selected_option")
        valor = opcion.get("value") if isinstance(opcion, dict) else None
        await self._ia.elegir(estado.ia, valor, respond)

    async def enviar_mensaje(self, identificador_destino: str, mensaje: str) -> None:
        """Envía una notificación futura mediante el cliente autenticado de Bolt."""

        if self._aplicacion is None:
            raise RuntimeError("La interfaz Slack todavía no está inicializada.")
        await self._aplicacion.client.chat_postMessage(
            channel=identificador_destino,
            text=mensaje[:LIMITE_MENSAJE_SLACK],
        )

    @staticmethod
    async def _responder(
        responder: ResponderSlack,
        texto: str,
        **opciones: object,
    ) -> None:
        await responder(
            text=texto[:LIMITE_MENSAJE_SLACK],
            response_type="ephemeral",
            **opciones,
        )

    @staticmethod
    def _cadena_identificador(valor: object) -> str | None:
        if not isinstance(valor, str):
            return None
        valor = valor.strip().upper()
        return valor if PATRON_IDENTIFICADOR_SLACK.fullmatch(valor) else None

    @classmethod
    def _extraer_solicitud_comando(cls, comando: object) -> SolicitudSlack | None:
        if not isinstance(comando, dict) or comando.get("command") != "/hermes":
            return None
        equipo = cls._cadena_identificador(comando.get("team_id"))
        usuario = cls._cadena_identificador(comando.get("user_id"))
        canal = cls._cadena_identificador(comando.get("channel_id"))
        if equipo is None or usuario is None or canal is None:
            return None
        return SolicitudSlack(equipo, usuario, canal, uuid4().hex)

    @classmethod
    def _extraer_solicitud_accion(cls, cuerpo: object) -> SolicitudSlack | None:
        if not isinstance(cuerpo, dict):
            return None
        equipo_datos = cuerpo.get("team")
        usuario_datos = cuerpo.get("user")
        canal_datos = cuerpo.get("channel")
        if not all(isinstance(datos, dict) for datos in (equipo_datos, usuario_datos, canal_datos)):
            return None
        equipo = cls._cadena_identificador(equipo_datos.get("id"))
        usuario = cls._cadena_identificador(usuario_datos.get("id"))
        canal = cls._cadena_identificador(canal_datos.get("id"))
        if equipo is None or usuario is None or canal is None:
            return None
        return SolicitudSlack(equipo, usuario, canal, uuid4().hex)

    def _obtener_estado(self, identidad: str) -> EstadoUsuarioSlack | None:
        ahora = monotonic()
        estado = self._estados.get(identidad)
        if estado is not None:
            estado.ultimo_uso = ahora
            return estado
        if len(self._estados) >= MAX_ESTADOS_SLACK:
            limite = ahora - TIEMPO_RETENCION_ESTADO_SEGUNDOS
            inactivos = [
                clave
                for clave, actual in self._estados.items()
                if actual.ultimo_uso < limite and not actual.ia.activa
            ]
            for clave in inactivos:
                self._estados.pop(clave, None)
        if len(self._estados) >= MAX_ESTADOS_SLACK:
            return None
        estado = EstadoUsuarioSlack()
        self._estados[identidad] = estado
        return estado

    @staticmethod
    def _admitir_solicitud(estado: EstadoUsuarioSlack) -> bool:
        ahora = monotonic()
        limite = ahora - 60
        while estado.solicitudes_recientes and estado.solicitudes_recientes[0] < limite:
            estado.solicitudes_recientes.popleft()
        if len(estado.solicitudes_recientes) >= MAX_SOLICITUDES_SLACK_POR_MINUTO:
            return False
        estado.solicitudes_recientes.append(ahora)
        return True

    async def _autorizar(
        self,
        solicitud: SolicitudSlack,
        responder: ResponderSlack,
    ) -> EstadoUsuarioSlack | None:
        if not solicitud.identificador_canal.startswith("D"):
            await self._responder(
                responder,
                "Por seguridad, Hermes solo atiende mensajes directos en Slack.",
            )
            return None
        estado = self._obtener_estado(solicitud.identidad_externa)
        if estado is None or not self._admitir_solicitud(estado):
            await self._responder(
                responder,
                "Se alcanzó el límite temporal de solicitudes. Inténtalo nuevamente en un minuto.",
            )
            return None
        try:
            await self._gestor.comprobar_acceso(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
            )
        except ErrorIdentidadMensajeriaNoAutorizada:
            await self._responder(
                responder,
                "Acceso denegado. Solicita la vinculación de estos identificadores: "
                f"equipo {solicitud.identificador_equipo}, "
                f"usuario {solicitud.identificador_usuario}.",
            )
            return None
        return estado

    @staticmethod
    def _convertir_entero(texto: str, maximo: int) -> int | None:
        if not texto.isascii() or not texto.isdigit() or len(texto) > len(str(maximo)):
            return None
        valor = int(texto)
        return valor if 1 <= valor <= maximo else None

    @staticmethod
    def _texto_ayuda() -> str:
        return (
            "Uso: /hermes <subcomando> [parámetros]\n"
            "ayuda · servidores · registrar_servidor · grupos · seleccionar <id> · "
            "seleccionar_grupo <id> · seleccionar_todos · seleccion\n"
            "ia [modelos|estado|detener|salir|<instrucción>]\n"
            "diagnostico · identidad · proceso <id> · servicio <nombre>\n"
            "iniciar_servicio <nombre> · detener_servicio <nombre> · "
            "reiniciar_servicio <nombre> · usuarios · crear_usuario <cuenta> [nombre]\n"
            "agregar_grupo <cuenta> <grupo> · quitar_grupo <cuenta> <grupo> · "
            "bloquear_usuario <cuenta> · desbloquear_usuario <cuenta> · "
            "eliminar_usuario <cuenta> · archivo_info <ruta> · "
            "descargar_archivo <ruta> · aplicaciones · estado_aplicacion <id> · "
            "desplegar <id> <versión> <ruta> · "
            "revertir_despliegue <id_app> <id_despliegue> · reiniciar · cancelar\n"
            "capacidad · procesos [limite] · detener_proceso <pid> <identidad_inicio> [forzar] · "
            "puertos · servicios_fallidos · eventos · alertas [activa|recuperada|todas] · monitoreo [cpu ram disco [servicios...]]"
        )

    async def recibir_comando(
        self,
        ack: ResponderSlack,
        command: dict[str, Any],
        respond: ResponderSlack,
    ) -> None:
        """Confirma la recepción antes de consultar base de datos o SSH."""

        await ack()
        solicitud = self._extraer_solicitud_comando(command)
        if solicitud is None:
            await self._responder(respond, "La solicitud de Slack no tiene un formato válido.")
            return
        texto = command.get("text", "")
        if not isinstance(texto, str) or len(texto) > LIMITE_TEXTO_IA_SLACK:
            await self._responder(respond, "El comando supera el tamaño permitido.")
            return
        partes = texto.split(maxsplit=1)
        subcomando = partes[0].lower() if partes else "ayuda"
        resto = partes[1] if len(partes) == 2 else ""
        if subcomando != "ia" and len(texto) > LIMITE_TEXTO_COMANDO_SLACK:
            await self._responder(respond, "El comando supera el tamaño permitido.")
            return
        estado = await self._autorizar(solicitud, respond)
        if estado is None:
            return
        if subcomando == "ia":
            if self._aplicacion is None:
                await self._responder(respond, "La interfaz de Slack no está inicializada.")
                return
            await self._ia.comando(
                resto, solicitud, estado.ia, estado.seleccion, respond, self._aplicacion.client
            )
            return
        if subcomando == "clave_servidor":
            await self._recibir_contrasena_ssh(resto, solicitud, estado, respond)
            return
        await self._despachar(subcomando, resto.split(), solicitud, estado, respond)

    async def _despachar(
        self,
        subcomando: str,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if subcomando in {"ayuda", "inicio"} and not argumentos:
            await self._responder(responder, self._texto_ayuda())
        elif subcomando == "servidores" and not argumentos:
            await self._mostrar_servidores(solicitud, responder)
        elif subcomando == "registrar_servidor":
            await self._registrar_servidor(argumentos, solicitud, estado, responder)
        elif subcomando == "grupos" and not argumentos:
            await self._mostrar_grupos(solicitud, responder)
        elif subcomando == "seleccionar":
            await self._seleccionar_servidor(argumentos, solicitud, estado, responder)
        elif subcomando == "seleccionar_grupo":
            await self._seleccionar_grupo(argumentos, solicitud, estado, responder)
        elif subcomando == "seleccionar_todos" and not argumentos:
            await self._seleccionar_todos(solicitud, estado, responder)
        elif subcomando == "seleccion" and not argumentos:
            await self._mostrar_seleccion(solicitud, estado, responder)
        elif subcomando in {"alertas", "monitoreo"}:
            try:
                if subcomando == "monitoreo" and argumentos:
                    datos = interpretar_umbrales(argumentos)
                    seleccion = estado.seleccion
                    if (
                        seleccion is None
                        or seleccion.ids_servidores is None
                        or len(seleccion.ids_servidores) != 1
                    ):
                        await self._responder(
                            responder, "Selecciona un solo servidor para configurar sus umbrales."
                        )
                        return
                    await self._gestor.configurar_monitoreo(
                        solicitud.identidad_externa,
                        solicitud.identificador_solicitud,
                        seleccion.ids_servidores[0],
                        datos,
                    )
                    await self._responder(
                        responder,
                        "Política de monitoreo guardada. Requiere el proceso de monitoreo y un destino suscrito activos.",
                    )
                    return
                if len(argumentos) > 1 or (
                    argumentos and argumentos[0] not in {"activa", "recuperada", "todas"}
                ):
                    raise ValueError("filtro no válido")
                filtro = argumentos[0] if argumentos else "activa"
                registros = await self._gestor.consultar_monitoreo(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    configuraciones=subcomando == "monitoreo",
                    estado=None if filtro == "todas" else EstadoAlerta(filtro),
                )
                for parte in dividir_texto(
                    formatear_monitoreo(registros, subcomando == "monitoreo"), LIMITE_MENSAJE_SLACK
                ):
                    await self._responder(responder, parte)
            except (ValueError, ValidationError):
                await self._responder(
                    responder,
                    "Uso: /hermes alertas [activa|recuperada|todas] o /hermes monitoreo [cpu ram disco [servicios...]].",
                )
            except ErrorHermes as error:
                await self._responder(responder, error.mensaje)
        elif subcomando in COMANDOS_OPERACION:
            try:
                codigo, datos, sensible = interpretar_operacion_chat(subcomando, argumentos)
            except (ValueError, ErrorHermes):
                await self._responder(
                    responder,
                    f"Uso correcto: /hermes {subcomando} {COMANDOS_OPERACION[subcomando][1]}",
                )
                return
            if sensible:
                await self._solicitar_accion_sensible(
                    solicitud,
                    estado,
                    codigo,
                    datos,
                    f"detener el proceso {datos.parametros['id_proceso']} (forzado: {datos.parametros['forzar']})",
                    responder,
                )
            else:
                await self._ejecutar_accion(solicitud, estado, codigo, datos, responder)
        elif subcomando in {"diagnostico", "identidad"} and not argumentos:
            codigo = "obtener_diagnostico" if subcomando == "diagnostico" else "obtener_identidad"
            await self._ejecutar_accion(
                solicitud,
                estado,
                codigo,
                SolicitudEjecucionAccion(),
                responder,
            )
        elif subcomando == "proceso":
            await self._consultar_proceso(argumentos, solicitud, estado, responder)
        elif subcomando == "servicio":
            await self._consultar_servicio(argumentos, solicitud, estado, responder)
        elif subcomando == "usuarios" and not argumentos:
            await self._ejecutar_accion(
                solicitud,
                estado,
                "listar_usuarios_sistema",
                SolicitudEjecucionAccion(),
                responder,
            )
        elif subcomando == "archivo_info":
            await self._consultar_archivo(argumentos, solicitud, estado, responder)
        elif subcomando == "descargar_archivo":
            await self._descargar_archivo(argumentos, solicitud, estado, responder)
        elif subcomando == "aplicaciones" and not argumentos:
            await self._mostrar_aplicaciones(solicitud, responder)
        elif subcomando == "estado_aplicacion":
            await self._consultar_estado_aplicacion(argumentos, solicitud, responder)
        elif subcomando == "desplegar":
            await self._solicitar_despliegue(argumentos, solicitud, estado, responder)
        elif subcomando == "revertir_despliegue":
            await self._solicitar_reversion_despliegue(argumentos, solicitud, estado, responder)
        elif subcomando == "crear_usuario":
            await self._crear_usuario_sistema(argumentos, solicitud, estado, responder)
        elif subcomando in {"agregar_grupo", "quitar_grupo"}:
            await self._cambiar_grupo_usuario(
                subcomando,
                argumentos,
                solicitud,
                estado,
                responder,
            )
        elif subcomando in {
            "bloquear_usuario",
            "desbloquear_usuario",
            "eliminar_usuario",
        }:
            await self._cambiar_estado_usuario(
                subcomando,
                argumentos,
                solicitud,
                estado,
                responder,
            )
        elif subcomando in {
            "iniciar_servicio",
            "detener_servicio",
            "reiniciar_servicio",
        }:
            await self._solicitar_servicio(
                subcomando,
                argumentos,
                solicitud,
                estado,
                responder,
            )
        elif subcomando == "reiniciar" and not argumentos:
            await self._solicitar_accion_sensible(
                solicitud,
                estado,
                "reiniciar_servidor",
                SolicitudEjecucionAccion(),
                "reiniciar la selección",
                responder,
            )
        elif subcomando == "cancelar" and not argumentos:
            habia_confirmacion = estado.confirmacion is not None or estado.alta is not None
            estado.confirmacion = None
            estado.alta = None
            texto = (
                "Confirmación cancelada."
                if habia_confirmacion
                else "No hay confirmaciones pendientes."
            )
            await self._responder(responder, texto)
        else:
            await self._responder(
                responder,
                "Subcomando no reconocido o parámetros incorrectos. Usa `/hermes ayuda`.",
            )

    @staticmethod
    def _id_servidor_archivos(estado: EstadoUsuarioSlack) -> int | None:
        seleccion = estado.seleccion
        ids = seleccion.ids_servidores if seleccion is not None else None
        return ids[0] if ids is not None and len(ids) == 1 else None

    async def _consultar_archivo(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        ruta = " ".join(argumentos).strip()
        id_servidor = self._id_servidor_archivos(estado)
        if id_servidor is None:
            await self._responder(
                responder, "Selecciona un único servidor para administrar archivos."
            )
            return
        if not ruta:
            await self._responder(responder, "Uso correcto: `/hermes archivo_info <ruta>`.")
            return
        try:
            informacion = await self._gestor.consultar_informacion_archivo(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_servidor,
                ruta,
            )
        except ErrorHermes as error:
            await self._responder(
                responder, f"No fue posible consultar el archivo: {error.mensaje}"
            )
            return
        await self._responder(
            responder,
            f"Servidor: {informacion.nombre_servidor}\n"
            f"Archivo: {informacion.nombre_archivo}\n"
            f"Tipo: {informacion.tipo}\n"
            f"Tamaño: {informacion.tamano_bytes if informacion.tamano_bytes is not None else 'No disponible'} bytes",
        )

    async def _descargar_archivo(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        ruta = " ".join(argumentos).strip()
        id_servidor = self._id_servidor_archivos(estado)
        if id_servidor is None:
            await self._responder(
                responder, "Selecciona un único servidor para administrar archivos."
            )
            return
        if not ruta:
            await self._responder(responder, "Uso correcto: `/hermes descargar_archivo <ruta>`.")
            return
        if self._aplicacion is None:
            await self._responder(
                responder, "La entrega de archivos de Slack no está inicializada."
            )
            return
        try:
            descarga = await self._gestor.descargar_archivo(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_servidor,
                ruta,
            )
        except ErrorHermes as error:
            await self._responder(
                responder, f"No fue posible descargar el archivo: {error.mensaje}"
            )
            return
        await self._aplicacion.client.files_upload_v2(
            channel=solicitud.identificador_canal,
            filename=descarga.nombre_archivo,
            content=descarga.contenido,
            title=descarga.nombre_archivo,
            initial_comment="Archivo descargado de forma segura por Hermes.",
        )
        await self._responder(responder, "El archivo se envió en esta conversación directa.")

    async def _mostrar_aplicaciones(
        self,
        solicitud: SolicitudSlack,
        responder: ResponderSlack,
    ) -> None:
        try:
            aplicaciones = await self._gestor.consultar_aplicaciones(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
            )
        except ErrorHermes as error:
            await self._responder(
                responder, f"No fue posible consultar aplicaciones: {error.mensaje}"
            )
            return
        if not aplicaciones:
            await self._responder(responder, "No hay aplicaciones administradas registradas.")
            return
        lineas = [
            f"{aplicacion.id_aplicacion_administrada} · {aplicacion.nombre} · "
            f"servidor {aplicacion.id_servidor} · "
            f"{aplicacion.version_actual or 'sin despliegue'}"
            for aplicacion in aplicaciones
        ]
        await self._responder(responder, "Aplicaciones administradas:\n" + "\n".join(lineas))

    async def _consultar_estado_aplicacion(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        responder: ResponderSlack,
    ) -> None:
        id_aplicacion = (
            self._convertir_entero(argumentos[0], MAX_ID_SERVIDOR) if len(argumentos) == 1 else None
        )
        if id_aplicacion is None:
            await self._responder(
                responder, "Uso correcto: `/hermes estado_aplicacion <id_aplicacion>`."
            )
            return
        try:
            estado = await self._gestor.consultar_estado_aplicacion(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_aplicacion,
            )
        except ErrorHermes as error:
            await self._responder(
                responder, f"No fue posible consultar la aplicación: {error.mensaje}"
            )
            return
        integridad = (
            "verificada"
            if estado.integridad_verificada is True
            else "incorrecta"
            if estado.integridad_verificada is False
            else "sin referencia"
        )
        servicio = (
            f"{estado.servicio}: {estado.estado_servicio}"
            if estado.servicio is not None
            else "no asociado"
        )
        await self._responder(
            responder,
            f"Aplicación: {estado.nombre_aplicacion}\n"
            f"Servidor: {estado.nombre_servidor}\n"
            f"Sistema: {estado.sistema_operativo.value}\n"
            f"Versión: {estado.version_actual or 'sin despliegue'}\n"
            f"Estado: {estado.estado}\n"
            f"Integridad: {integridad}\n"
            f"Servicio: {servicio}",
        )

    async def _solicitar_despliegue(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        id_aplicacion = (
            self._convertir_entero(argumentos[0], MAX_ID_SERVIDOR) if len(argumentos) >= 3 else None
        )
        if id_aplicacion is None:
            await self._responder(
                responder,
                "Uso correcto: `/hermes desplegar <id_aplicacion> <version> <ruta_artefacto>`.",
            )
            return
        try:
            datos = SolicitudDespliegue(
                version=argumentos[1],
                ruta_artefacto=" ".join(argumentos[2:]),
            )
            aplicacion = await self._gestor.comprobar_despliegue(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_aplicacion,
                datos,
            )
        except ValidationError:
            await self._responder(responder, "La versión o ruta del artefacto no es válida.")
            return
        except ErrorHermes as error:
            await self._responder(
                responder, f"No se puede solicitar el despliegue: {error.mensaje}"
            )
            return
        await self._crear_confirmacion(
            estado,
            ConfirmacionDespliegueSlack(
                operacion="desplegar",
                id_aplicacion=id_aplicacion,
                id_despliegue=None,
                solicitud=datos,
                codigo_aleatorio=secrets.token_urlsafe(12),
                vence_en=monotonic() + self._configuracion.tiempo_confirmacion_slack_segundos,
            ),
            f"instalar la versión {datos.version} de {aplicacion.nombre}",
            responder,
        )

    async def _solicitar_reversion_despliegue(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        ids = (
            [self._convertir_entero(valor, MAX_ID_SERVIDOR) for valor in argumentos]
            if len(argumentos) == 2
            else []
        )
        if len(ids) != 2 or any(identificador is None for identificador in ids):
            await self._responder(
                responder,
                "Uso correcto: `/hermes revertir_despliegue <id_aplicacion> <id_despliegue>`.",
            )
            return
        id_aplicacion, id_despliegue = ids
        if id_aplicacion is None or id_despliegue is None:
            return
        try:
            aplicacion = await self._gestor.comprobar_reversion_despliegue(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_aplicacion,
                id_despliegue,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No se puede solicitar la reversión: {error.mensaje}")
            return
        await self._crear_confirmacion(
            estado,
            ConfirmacionDespliegueSlack(
                operacion="revertir",
                id_aplicacion=id_aplicacion,
                id_despliegue=id_despliegue,
                solicitud=None,
                codigo_aleatorio=secrets.token_urlsafe(12),
                vence_en=monotonic() + self._configuracion.tiempo_confirmacion_slack_segundos,
            ),
            f"restaurar la versión anterior de {aplicacion.nombre}",
            responder,
        )

    async def _crear_confirmacion(
        self,
        estado: EstadoUsuarioSlack,
        confirmacion: ConfirmacionDespliegueSlack | AltaPendiente,
        descripcion: str,
        responder: ResponderSlack,
    ) -> None:
        estado.confirmacion = confirmacion
        bloques = [
            {
                "type": "section",
                "text": {
                    "type": "plain_text",
                    "text": f"¿Confirmas {descripcion}?",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Confirmar"},
                        "style": "danger",
                        "action_id": "hermes_confirmar",
                        "value": confirmacion.codigo_aleatorio,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Cancelar"},
                        "action_id": "hermes_cancelar",
                        "value": confirmacion.codigo_aleatorio,
                    },
                ],
            },
        ]
        await self._responder(
            responder,
            f"¿Confirmas {descripcion}?",
            blocks=bloques,
        )

    async def _mostrar_servidores(
        self,
        solicitud: SolicitudSlack,
        responder: ResponderSlack,
    ) -> None:
        try:
            servidores = await self._gestor.consultar_servidores(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
            )
        except ErrorHermes as error:
            await self._responder(
                responder, f"No fue posible consultar servidores: {error.mensaje}"
            )
            return
        if not servidores:
            await self._responder(responder, "No hay servidores activos disponibles.")
            return
        lineas = [
            f"{servidor.id_servidor} · {servidor.nombre} · {servidor.sistema_operativo.value}"
            for servidor in servidores
        ]
        await self._responder(responder, "Servidores activos:\n" + "\n".join(lineas))

    async def _registrar_servidor(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        estado.alta = None
        if isinstance(estado.confirmacion, AltaPendiente):
            estado.confirmacion = None
        try:
            if len(argumentos) == 4:
                datos = interpretar_registro_simple(argumentos)
                alta = await self._gestor.iniciar_registro(
                    solicitud.identidad_externa, solicitud.identificador_solicitud, datos
                )
                pendiente = AltaPendiente(
                    alta, secrets.token_hex(8), self._vence_alta(), alta.conocida
                )
                estado.alta = pendiente
                if alta.conocida:
                    await self._responder(responder, PEDIR_CONTRASENA)
                else:
                    await self._crear_confirmacion(
                        estado,
                        pendiente,
                        f"confiar en {datos.direccion} tras comprobar su huella "
                        f"{alta.datos.huella_clave_host}",
                        responder,
                    )
                return
            datos = interpretar_registro(argumentos)
            servidor = await self._gestor.registrar_servidor(
                solicitud.identidad_externa, solicitud.identificador_solicitud, datos
            )
        except ValueError:
            await self._responder(
                responder,
                f"/hermes registrar_servidor {ARGUMENTOS_REGISTRO}\n"
                f"Ejemplo /hermes registrar_servidor {EJEMPLO_REGISTRO}\n"
                "Luego te pediré la contraseña SSH.",
            )
            return
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible registrar: {error.mensaje}")
            return
        await self._responder(
            responder,
            f"Servidor {servidor.nombre} verificado y registrado con ID {servidor.id_servidor}. "
            f"Usa /hermes seleccionar {servidor.id_servidor}.",
        )

    def _vence_alta(self) -> float:
        return monotonic() + self._configuracion.tiempo_confirmacion_slack_segundos

    async def _recibir_contrasena_ssh(
        self,
        contrasena: str,
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        pendiente = estado.alta
        if pendiente is None or pendiente.vence_en < monotonic():
            estado.alta = None
            await self._responder(responder, "Primero usa /hermes registrar_servidor.")
            return
        if not pendiente.confirmada:
            await self._responder(responder, "Confirma primero la identidad del servidor.")
            return
        if not contrasena:
            await self._responder(responder, PEDIR_CONTRASENA)
            return
        estado.alta = None
        try:
            servidor = await self._gestor.finalizar_registro(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                pendiente.ssh,
                contrasena,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible registrar: {error.mensaje}")
            return
        await self._responder(
            responder,
            f"Servidor {servidor.nombre} registrado. Usa /hermes seleccionar {servidor.id_servidor}.",
        )

    async def _mostrar_grupos(
        self,
        solicitud: SolicitudSlack,
        responder: ResponderSlack,
    ) -> None:
        try:
            grupos = await self._gestor.consultar_grupos(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible consultar grupos: {error.mensaje}")
            return
        if not grupos:
            await self._responder(responder, "No hay grupos registrados.")
            return
        lineas = [
            f"{grupo.id_grupo} · {grupo.nombre} · {len(grupo.servidores)} servidor(es)"
            for grupo in grupos
        ]
        await self._responder(responder, "Grupos registrados:\n" + "\n".join(lineas))

    async def _seleccionar_servidor(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        id_servidor = (
            self._convertir_entero(argumentos[0], MAX_ID_SERVIDOR) if len(argumentos) == 1 else None
        )
        if id_servidor is None:
            await self._responder(responder, "Uso correcto: `/hermes seleccionar <id>`.")
            return
        try:
            servidor = await self._gestor.consultar_servidor(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                id_servidor,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible seleccionar: {error.mensaje}")
            return
        estado.seleccion = SeleccionServidores(ids_servidores=[servidor.id_servidor])
        estado.confirmacion = None
        await self._responder(
            responder,
            f"Servidor seleccionado: {servidor.nombre} (id {servidor.id_servidor}).",
        )

    async def _seleccionar_grupo(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        id_grupo = (
            self._convertir_entero(argumentos[0], MAX_ID_SERVIDOR) if len(argumentos) == 1 else None
        )
        if id_grupo is None:
            await self._responder(responder, "Uso correcto: `/hermes seleccionar_grupo <id>`.")
            return
        seleccion = SeleccionServidores(id_grupo=id_grupo)
        try:
            cantidad = await self._gestor.comprobar_seleccion_multiple(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                seleccion,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible seleccionar: {error.mensaje}")
            return
        estado.seleccion = seleccion
        estado.confirmacion = None
        await self._responder(
            responder,
            f"Grupo seleccionado: id {id_grupo}, {cantidad} servidor(es).",
        )

    async def _seleccionar_todos(
        self,
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        seleccion = SeleccionServidores(todos=True)
        try:
            cantidad = await self._gestor.comprobar_seleccion_multiple(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                seleccion,
            )
        except ErrorHermes as error:
            await self._responder(responder, f"No fue posible seleccionar: {error.mensaje}")
            return
        estado.seleccion = seleccion
        estado.confirmacion = None
        await self._responder(
            responder,
            f"Selección activa: todos los servidores activos ({cantidad}).",
        )

    async def _mostrar_seleccion(
        self,
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        seleccion = estado.seleccion
        if seleccion is None:
            await self._responder(responder, "No hay servidores seleccionados.")
            return
        ids = seleccion.ids_servidores
        if ids is not None and len(ids) == 1:
            try:
                servidor = await self._gestor.consultar_servidor(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    ids[0],
                )
            except ErrorHermes as error:
                estado.seleccion = None
                await self._responder(
                    responder,
                    f"La selección dejó de estar disponible: {error.mensaje}",
                )
                return
            await self._responder(
                responder,
                f"Servidor: {servidor.nombre}\nIdentificador: {servidor.id_servidor}\n"
                f"Sistema: {servidor.sistema_operativo.value}",
            )
            return
        try:
            cantidad = await self._gestor.comprobar_seleccion_multiple(
                solicitud.identidad_externa,
                solicitud.identificador_solicitud,
                seleccion,
            )
        except ErrorHermes as error:
            estado.seleccion = None
            await self._responder(
                responder,
                f"La selección dejó de estar disponible: {error.mensaje}",
            )
            return
        descripcion = (
            f"Grupo seleccionado: id {seleccion.id_grupo}"
            if seleccion.id_grupo is not None
            else "Todos los servidores activos"
        )
        await self._responder(responder, f"{descripcion}\nServidores incluidos ahora: {cantidad}.")

    async def _consultar_proceso(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        id_proceso = (
            self._convertir_entero(argumentos[0], MAX_ID_PROCESO) if len(argumentos) == 1 else None
        )
        if id_proceso is None:
            await self._responder(responder, "Uso correcto: `/hermes proceso <id>`.")
            return
        await self._ejecutar_accion(
            solicitud,
            estado,
            "consultar_proceso",
            SolicitudEjecucionAccion(parametros={"id_proceso": id_proceso}),
            responder,
        )

    async def _consultar_servicio(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if len(argumentos) != 1:
            await self._responder(responder, "Uso correcto: `/hermes servicio <nombre>`.")
            return
        await self._ejecutar_accion(
            solicitud,
            estado,
            "consultar_servicio",
            SolicitudEjecucionAccion(parametros={"nombre_servicio": argumentos[0]}),
            responder,
        )

    async def _crear_usuario_sistema(
        self,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if not argumentos:
            await self._responder(
                responder,
                "Uso correcto: `/hermes crear_usuario <cuenta> [nombre para mostrar]`.",
            )
            return
        nombre_usuario = argumentos[0]
        nombre_mostrar = " ".join(argumentos[1:]) or None
        await self._solicitar_accion_sensible(
            solicitud,
            estado,
            "crear_usuario_sistema",
            SolicitudEjecucionAccion(
                parametros={
                    "nombre_usuario": nombre_usuario,
                    "nombre_mostrar": nombre_mostrar,
                }
            ),
            f"crear la cuenta local {nombre_usuario}, inicialmente deshabilitada",
            responder,
        )

    async def _cambiar_grupo_usuario(
        self,
        subcomando: str,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if len(argumentos) < 2:
            await self._responder(
                responder,
                f"Uso correcto: `/hermes {subcomando} <cuenta> <grupo>`.",
            )
            return
        operacion = "agregar" if subcomando == "agregar_grupo" else "quitar"
        nombre_usuario = argumentos[0]
        nombre_grupo = " ".join(argumentos[1:])
        await self._solicitar_accion_sensible(
            solicitud,
            estado,
            "cambiar_grupo_usuario_sistema",
            SolicitudEjecucionAccion(
                parametros={
                    "nombre_usuario": nombre_usuario,
                    "nombre_grupo": nombre_grupo,
                    "operacion_grupo": operacion,
                    "autorizar_cuenta_protegida": False,
                }
            ),
            f"{operacion} la cuenta {nombre_usuario} en el grupo {nombre_grupo}",
            responder,
        )

    async def _cambiar_estado_usuario(
        self,
        subcomando: str,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if len(argumentos) != 1:
            await self._responder(
                responder,
                f"Uso correcto: `/hermes {subcomando} <cuenta>`.",
            )
            return
        configuraciones = {
            "bloquear_usuario": ("bloquear_usuario_sistema", "bloquear"),
            "desbloquear_usuario": ("desbloquear_usuario_sistema", "habilitar"),
            "eliminar_usuario": (
                "eliminar_usuario_sistema",
                "eliminar junto con su directorio de usuario",
            ),
        }
        codigo_accion, verbo = configuraciones[subcomando]
        nombre_usuario = argumentos[0]
        await self._solicitar_accion_sensible(
            solicitud,
            estado,
            codigo_accion,
            SolicitudEjecucionAccion(
                parametros={
                    "nombre_usuario": nombre_usuario,
                    "autorizar_cuenta_protegida": False,
                }
            ),
            f"{verbo} la cuenta local {nombre_usuario}",
            responder,
        )

    async def _ejecutar_accion(
        self,
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        codigo_accion: str,
        datos: SolicitudEjecucionAccion,
        responder: ResponderSlack,
    ) -> None:
        seleccion = estado.seleccion
        if seleccion is None:
            await self._responder(
                responder,
                "Selecciona primero un servidor, un grupo o todos los servidores.",
            )
            return
        try:
            ids = seleccion.ids_servidores
            if ids is not None and len(ids) == 1:
                resultado = await self._gestor.ejecutar_accion(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    ids[0],
                    codigo_accion,
                    datos,
                )
                if resultado.accion in ACCIONES_OPERACION:
                    texto = f"Servidor: {resultado.nombre_servidor}\n" + formatear_operacion(
                        resultado.accion.value, resultado.datos
                    )
                    for parte in dividir_texto(texto, LIMITE_MENSAJE_SLACK):
                        await self._responder(responder, parte)
                elif resultado.accion.value == "listar_usuarios_sistema":
                    for texto in formatear_listado_usuarios(
                        resultado.nombre_servidor,
                        resultado.sistema_operativo,
                        resultado.datos,
                        LIMITE_MENSAJE_SLACK,
                    ):
                        await self._responder(responder, texto)
                else:
                    await self._responder(responder, self._formatear_resultado(resultado))
            else:
                resultado_multiple = await self._gestor.ejecutar_accion_multiple(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    codigo_accion,
                    SolicitudEjecucionMultiple(
                        seleccion=seleccion,
                        parametros=datos.parametros,
                        confirmar=datos.confirmar,
                    ),
                )
                for texto in self._formatear_resultado_multiple(resultado_multiple):
                    await self._responder(responder, texto)
        except ErrorHermes as error:
            await self._responder(responder, f"La operación no se completó: {error.mensaje}")

    @staticmethod
    def _formatear_sistema(sistema: SistemaOperativo) -> str:
        return "Linux" if sistema is SistemaOperativo.LINUX else "Windows Server"

    def _formatear_resultado(self, resultado: ResultadoAccionRespuesta) -> str:
        encabezado = (
            f"Servidor: {resultado.nombre_servidor}\n"
            f"Sistema: {self._formatear_sistema(resultado.sistema_operativo)}\n"
        )
        if resultado.accion.value == "obtener_identidad":
            return (
                encabezado
                + f"Usuario remoto: {resultado.datos['usuario']}\n"
                + f"Equipo: {resultado.datos['nombre_equipo']}"
            )
        if resultado.accion.value == "consultar_proceso":
            return (
                encabezado
                + f"Proceso: {resultado.datos['id_proceso']}\n"
                + f"Nombre: {resultado.datos['nombre_proceso']}"
            )
        if resultado.accion.value == "obtener_diagnostico":
            return (
                encabezado
                + f"Estado: Disponible\nCPU: {resultado.datos.get('cpu_porcentaje')} %\n"
                + f"RAM: {resultado.datos.get('memoria_porcentaje')} %\n"
                + f"Disco: {resultado.datos.get('disco_porcentaje')} %"
            )
        if resultado.accion.value.endswith("servicio"):
            return (
                encabezado
                + f"Servicio: {resultado.datos.get('nombre_servicio')}\n"
                + f"Estado: {resultado.datos.get('estado')}\n"
                + f"Operación: {resultado.datos.get('accion_realizada')}"
            )
        if resultado.accion.value in {
            "crear_usuario_sistema",
            "cambiar_grupo_usuario_sistema",
            "bloquear_usuario_sistema",
            "desbloquear_usuario_sistema",
            "eliminar_usuario_sistema",
        }:
            return formatear_mutacion_usuario(
                resultado.nombre_servidor,
                resultado.sistema_operativo,
                resultado.datos,
            )
        return encabezado + "Reinicio programado en 60 segundos."

    @staticmethod
    def _formatear_resultado_multiple(
        resultado: ResultadoAccionMultipleRespuesta,
    ) -> list[str]:
        encabezado = (
            f"Acción múltiple: {resultado.accion.value}\n"
            f"Completados: {resultado.servidores_completados} · "
            f"Fallidos: {resultado.servidores_fallidos}\n"
        )
        lineas = []
        for elemento in resultado.resultados:
            nombre = elemento.nombre_servidor or f"id {elemento.id_servidor}"
            if elemento.estado == "error":
                linea = f"ERROR · {nombre}: {elemento.mensaje_error}"
            elif resultado.accion in ACCIONES_OPERACION and elemento.datos:
                linea = f"OK · {nombre}: " + resumir_operacion(
                    resultado.accion.value, elemento.datos
                )
            elif resultado.accion.value == "listar_usuarios_sistema" and elemento.datos:
                linea = f"OK · {nombre}: {elemento.datos.get('total_usuarios', 0)} usuario(s)"
            elif resultado.accion.value.endswith("usuario_sistema") and elemento.datos:
                linea = (
                    f"OK · {nombre}: cuenta "
                    f"{elemento.datos.get('nombre_usuario', 'no disponible')}, "
                    f"{elemento.datos.get('estado', 'desconocido')}"
                )
            else:
                linea = f"OK · {nombre}: completada"
            lineas.append(linea)
        mensajes: list[str] = []
        actual = encabezado
        for linea in lineas:
            candidato = f"{actual}\n{linea}"
            if len(candidato) > LIMITE_MENSAJE_SLACK and actual != encabezado:
                mensajes.append(actual)
                actual = f"Continuación:\n{linea}"
            else:
                actual = candidato
        mensajes.append(actual)
        return mensajes

    async def _solicitar_servicio(
        self,
        codigo_accion: str,
        argumentos: list[str],
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        responder: ResponderSlack,
    ) -> None:
        if len(argumentos) != 1:
            await self._responder(
                responder,
                f"Uso correcto: `/hermes {codigo_accion} <nombre>`.",
            )
            return
        await self._solicitar_accion_sensible(
            solicitud,
            estado,
            codigo_accion,
            SolicitudEjecucionAccion(parametros={"nombre_servicio": argumentos[0]}),
            f"{codigo_accion.replace('_', ' ')} {argumentos[0]}",
            responder,
        )

    async def _solicitar_accion_sensible(
        self,
        solicitud: SolicitudSlack,
        estado: EstadoUsuarioSlack,
        codigo_accion: str,
        datos: SolicitudEjecucionAccion,
        descripcion: str,
        responder: ResponderSlack,
    ) -> None:
        seleccion = estado.seleccion
        if seleccion is None:
            await self._responder(responder, "Selecciona primero uno o más servidores.")
            return
        try:
            ids = seleccion.ids_servidores
            if ids is not None and len(ids) == 1:
                servidor = await self._gestor.comprobar_accion_sensible(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    ids[0],
                    codigo_accion,
                    datos,
                )
                seleccion_fijada = SeleccionServidores(ids_servidores=[servidor.id_servidor])
                destino = servidor.nombre
            else:
                seleccion_fijada, cantidad = await self._gestor.comprobar_accion_sensible_multiple(
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    codigo_accion,
                    SolicitudEjecucionMultiple(
                        seleccion=seleccion,
                        parametros=datos.parametros,
                    ),
                )
                destino = f"{cantidad} servidores"
        except ErrorHermes as error:
            await self._responder(
                responder,
                f"No se puede solicitar la operación: {error.mensaje}",
            )
            return
        codigo_aleatorio = secrets.token_urlsafe(12)
        estado.confirmacion = ConfirmacionSlack(
            seleccion=seleccion_fijada,
            codigo_accion=codigo_accion,
            solicitud=datos,
            codigo_aleatorio=codigo_aleatorio,
            vence_en=monotonic() + self._configuracion.tiempo_confirmacion_slack_segundos,
        )
        bloques = [
            {
                "type": "section",
                "text": {
                    "type": "plain_text",
                    "text": f"¿Confirmas {descripcion} en {destino}?",
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Confirmar"},
                        "style": "danger",
                        "action_id": "hermes_confirmar",
                        "value": codigo_aleatorio,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Cancelar"},
                        "action_id": "hermes_cancelar",
                        "value": codigo_aleatorio,
                    },
                ],
            },
        ]
        await self._responder(
            responder,
            f"Confirma la operación sobre {destino}.",
            blocks=bloques,
        )

    async def resolver_confirmacion(
        self,
        ack: ResponderSlack,
        body: dict[str, Any],
        respond: ResponderSlack,
    ) -> None:
        """Reconoce primero el botón y luego valida identidad y desafío."""

        await ack()
        solicitud = self._extraer_solicitud_accion(body)
        acciones = body.get("actions") if isinstance(body, dict) else None
        accion = acciones[0] if isinstance(acciones, list) and len(acciones) == 1 else None
        if solicitud is None or not isinstance(accion, dict):
            await self._responder(respond, "La confirmación recibida no es válida.")
            return
        id_accion = accion.get("action_id")
        codigo = accion.get("value")
        if id_accion not in {"hermes_confirmar", "hermes_cancelar"} or not isinstance(codigo, str):
            await self._responder(respond, "La confirmación recibida no es válida.")
            return
        estado = await self._autorizar(solicitud, respond)
        if estado is None:
            return
        pendiente = estado.confirmacion
        if (
            pendiente is None
            or monotonic() > pendiente.vence_en
            or not compare_digest(codigo, pendiente.codigo_aleatorio)
        ):
            await self._responder(
                respond,
                "La confirmación no es válida o ha caducado.",
                replace_original=True,
            )
            return
        estado.confirmacion = None
        if isinstance(pendiente, AltaPendiente):
            if id_accion == "hermes_cancelar":
                estado.alta = None
                await self._responder(respond, "Alta cancelada.", replace_original=True)
            else:
                pendiente.confirmada = True
                pendiente.vence_en = self._vence_alta()
                await self._responder(respond, PEDIR_CONTRASENA, replace_original=True)
            return
        if id_accion == "hermes_cancelar":
            await self._responder(respond, "Operación cancelada.", replace_original=True)
            return
        await self._responder(respond, "Confirmación aceptada.", replace_original=True)
        if isinstance(pendiente, ConfirmacionDespliegueSlack):
            try:
                if pendiente.operacion == "desplegar" and pendiente.solicitud is not None:
                    resultado = await self._gestor.desplegar_aplicacion(
                        solicitud.identidad_externa,
                        solicitud.identificador_solicitud,
                        pendiente.id_aplicacion,
                        pendiente.solicitud.model_copy(update={"confirmar": True}),
                    )
                    texto = (
                        "Despliegue completado. Aplicación "
                        f"{resultado.id_aplicacion_administrada}, versión {resultado.version}."
                    )
                elif pendiente.operacion == "revertir" and pendiente.id_despliegue is not None:
                    resultado = await self._gestor.revertir_despliegue(
                        solicitud.identidad_externa,
                        solicitud.identificador_solicitud,
                        pendiente.id_aplicacion,
                        pendiente.id_despliegue,
                    )
                    texto = (
                        "Reversión completada. La aplicación "
                        f"{resultado.id_aplicacion_administrada} restauró la versión "
                        f"{resultado.version_anterior or 'inicial'}."
                    )
                else:
                    await self._responder(
                        respond, "La confirmación no contiene una operación válida."
                    )
                    return
            except ErrorHermes as error:
                await self._responder(respond, f"La operación no se completó: {error.mensaje}")
                return
            await self._responder(respond, texto)
            return
        estado.seleccion = pendiente.seleccion
        await self._ejecutar_accion(
            solicitud,
            estado,
            pendiente.codigo_accion,
            pendiente.solicitud.model_copy(update={"confirmar": True}),
            respond,
        )

    async def manejar_error(self, error: Exception) -> None:
        """Registra solo el tipo para no copiar payloads ni tokens."""

        registrador.error(
            "La interfaz Slack encontró un error controlado por su límite. tipo=%s",
            type(error).__name__,
        )


def crear_aplicacion_slack(
    configuracion: Configuracion,
    gestor: GestorSlack,
) -> AsyncApp:
    """Construye Bolt asíncrono para usarse exclusivamente mediante Socket Mode."""

    return InterfazSlack(gestor, configuracion).crear_aplicacion()
