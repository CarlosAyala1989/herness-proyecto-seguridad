"""Adaptación de mensajes Telegram hacia los casos de uso de Hermes."""

import logging
import secrets
from asyncio import to_thread
from collections import deque
from contextlib import suppress
from dataclasses import dataclass
from hmac import compare_digest
from importlib.resources import files
from io import BytesIO
from time import monotonic
from typing import Literal

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine
from telegram import (
    BotCommand,
    ForceReply,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    Update,
)
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackContext,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from aplicacion.acciones.registro import (
    ParametrosCambioGrupoUsuarioSistema,
    ParametrosNombreUsuarioSistema,
    ParametrosServicio,
)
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
from aplicacion.esquemas.inventario import ServidorResumen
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
from aplicacion.interfaces.telegram.ia import InterfazIATelegram
from aplicacion.interfaces.telegram.menus import (
    CLAVE_DATOS_DESPLIEGUE,
    CLAVE_MENU,
    TEXTO_DATOS_DESPLIEGUE,
    AccesoTelegram,
    AccionMenu,
    DatosDesplieguePendientes,
    MenuTelegram,
    RespuestaDatosDespliegue,
    ValorMenu,
)
from aplicacion.modelos.enumeraciones import EstadoAlerta, SistemaOperativo
from aplicacion.servicios.gestor_telegram import GestorTelegram

registrador = logging.getLogger(__name__)
CLAVE_SERVIDOR_SELECCIONADO = "id_servidor_seleccionado"
CLAVE_SELECCION_SERVIDORES = "seleccion_servidores"
CLAVE_CONFIRMACION_ACCION = "confirmacion_accion"
CLAVE_CONFIRMACION_DESPLIEGUE = "confirmacion_despliegue"
CLAVE_ALTA_SERVIDOR = "alta_servidor"
PEDIR_CONTRASENA = "Responde con la contraseña SSH de "
# Alias interno conservado para consumidores del hito anterior.
CLAVE_CONFIRMACION_REINICIO = CLAVE_CONFIRMACION_ACCION
LIMITE_MENSAJE_TELEGRAM = 4_000
MAX_SOLICITUDES_TELEGRAM_POR_MINUTO = 30
MAX_IDENTIDADES_EN_LIMITADOR = 5_000
MAX_ID_SERVIDOR = 9_223_372_036_854_775_807
MAX_ID_PROCESO = 4_194_304
MAX_MENSAJES_LIMPIEZA_TELEGRAM = 100
MAX_LOTES_LIMPIEZA_TELEGRAM = 16


@dataclass(frozen=True, slots=True)
class ConfirmacionAccionSensible:
    """Desafío efímero ligado a una acción y una selección inmutable."""

    seleccion: SeleccionServidores
    codigo_accion: str
    solicitud: SolicitudEjecucionAccion
    codigo_aleatorio: str
    vence_en: float


@dataclass(frozen=True, slots=True)
class ConfirmacionDespliegue:
    """Desafío ligado a una instalación o reversión ya autorizada."""

    operacion: Literal["desplegar", "revertir"]
    id_aplicacion: int
    id_despliegue: int | None
    solicitud: SolicitudDespliegue | None
    codigo_aleatorio: str
    vence_en: float


class RespuestaContrasenaSSH(filters.MessageFilter):
    """Reserva las respuestas al aviso de contraseña para que no lleguen a /ia."""

    def filter(self, mensaje: Message) -> bool:
        aviso = mensaje.reply_to_message
        return bool(
            aviso is not None
            and aviso.from_user is not None
            and aviso.from_user.is_bot
            and (aviso.text or "").startswith(PEDIR_CONTRASENA)
        )


COMANDOS_TELEGRAM = (
    BotCommand("inicio", "Iniciar Hermes y comprobar autorización"),
    BotCommand("ayuda", "Mostrar los comandos disponibles"),
    BotCommand("limpiar", "Borrar mensajes recientes del chat privado"),
    BotCommand("tutorial", "Descargar el tutorial completo en Markdown"),
    BotCommand("ia", "Elegir modelo y esfuerzo de Codex CLI local"),
    BotCommand("servidores", "Listar y seleccionar un servidor"),
    BotCommand("registrar_servidor", "Añadir una VPS por SSH"),
    BotCommand("grupos", "Listar y seleccionar un grupo"),
    BotCommand("seleccionar", "Elegir un servidor de la lista"),
    BotCommand("seleccionar_grupo", "Elegir un grupo de la lista"),
    BotCommand("seleccionar_todos", "Seleccionar todos los servidores activos"),
    BotCommand("seleccion", "Mostrar la selección actual"),
    BotCommand("diagnostico", "Consultar estado y recursos del servidor"),
    BotCommand("alertas", "Consultar alertas activas o recuperadas"),
    BotCommand("monitoreo", "Consultar o configurar umbrales de alertas"),
    *[
        BotCommand(nombre, f"Operación: {nombre.replace(chr(95), chr(32))}")
        for nombre in COMANDOS_OPERACION
    ],
    BotCommand("servicio", "Consultar un servicio del sistema"),
    BotCommand("iniciar_servicio", "Iniciar un servicio con confirmación"),
    BotCommand("detener_servicio", "Detener un servicio con confirmación"),
    BotCommand("reiniciar_servicio", "Reiniciar un servicio con confirmación"),
    BotCommand("usuarios", "Listar usuarios locales del servidor"),
    BotCommand("crear_usuario", "Crear una cuenta local deshabilitada"),
    BotCommand("agregar_grupo", "Agregar una cuenta a un grupo local"),
    BotCommand("quitar_grupo", "Quitar una cuenta de un grupo local"),
    BotCommand("bloquear_usuario", "Bloquear una cuenta con confirmación"),
    BotCommand("desbloquear_usuario", "Habilitar una cuenta con confirmación"),
    BotCommand("eliminar_usuario", "Eliminar una cuenta con confirmación"),
    BotCommand("archivo_info", "Consultar información de un archivo remoto"),
    BotCommand("descargar_archivo", "Descargar un archivo remoto permitido"),
    BotCommand("cargar_archivo", "Cargar el documento respondido sin sobrescribir"),
    BotCommand("aplicaciones", "Listar aplicaciones administradas"),
    BotCommand("estado_aplicacion", "Consultar una aplicación administrada"),
    BotCommand("desplegar", "Instalar una versión con confirmación"),
    BotCommand("revertir_despliegue", "Restaurar una versión con confirmación"),
    BotCommand("identidad", "Consultar identidad del servidor seleccionado"),
    BotCommand("proceso", "Elegir un proceso y consultar su estado"),
    BotCommand("reiniciar", "Solicitar un reinicio con confirmación"),
    BotCommand("cancelar", "Cancelar una confirmación pendiente"),
)


class InterfazTelegram(CanalMensajeria):
    """Traduce comandos y botones sin contener lógica SSH ni permisos propios."""

    def __init__(
        self,
        gestor: GestorTelegram,
        configuracion: Configuracion,
        motor_base_datos: AsyncEngine,
    ) -> None:
        self._gestor = gestor
        self._configuracion = configuracion
        self._motor_base_datos = motor_base_datos
        self._aplicacion: Application | None = None
        self._solicitudes_recientes: dict[int, deque[float]] = {}
        self._ia = InterfazIATelegram(gestor, configuracion, self._autorizar)

    def registrar(self, aplicacion: Application) -> None:
        """Registra todos los comandos antes de iniciar el sondeo."""

        self._aplicacion = aplicacion
        aplicacion.add_handler(
            MessageHandler(filters.TEXT & RespuestaDatosDespliegue(), self.recibir_datos_despliegue)
        )
        aplicacion.add_handler(
            MessageHandler(filters.TEXT & RespuestaContrasenaSSH(), self.recibir_contrasena_ssh)
        )
        self._ia.registrar(aplicacion)
        aplicacion.add_handler(CommandHandler(["inicio", "start"], self.iniciar))
        aplicacion.add_handler(CommandHandler("ayuda", self.mostrar_ayuda))
        aplicacion.add_handler(CommandHandler("limpiar", self.limpiar_chat))
        aplicacion.add_handler(CommandHandler("tutorial", self.enviar_tutorial))
        aplicacion.add_handler(CommandHandler("servidores", self.mostrar_servidores))
        aplicacion.add_handler(CommandHandler("registrar_servidor", self.registrar_servidor))
        aplicacion.add_handler(CommandHandler("grupos", self.mostrar_grupos))
        aplicacion.add_handler(CommandHandler("seleccionar", self.seleccionar_por_comando))
        aplicacion.add_handler(
            CommandHandler("seleccionar_grupo", self.seleccionar_grupo_por_comando)
        )
        aplicacion.add_handler(CommandHandler("seleccionar_todos", self.seleccionar_todos))
        aplicacion.add_handler(CommandHandler("seleccion", self.mostrar_seleccion))
        aplicacion.add_handler(CommandHandler("diagnostico", self.obtener_diagnostico))
        aplicacion.add_handler(CommandHandler(list(COMANDOS_OPERACION), self.operacion_ampliada))
        aplicacion.add_handler(CommandHandler(["alertas", "monitoreo"], self.operacion_monitoreo))
        aplicacion.add_handler(CommandHandler("servicio", self.consultar_servicio))
        aplicacion.add_handler(CommandHandler("iniciar_servicio", self.iniciar_servicio))
        aplicacion.add_handler(CommandHandler("detener_servicio", self.detener_servicio))
        aplicacion.add_handler(CommandHandler("reiniciar_servicio", self.reiniciar_servicio))
        aplicacion.add_handler(CommandHandler("usuarios", self.mostrar_usuarios_sistema))
        aplicacion.add_handler(CommandHandler("crear_usuario", self.crear_usuario_sistema))
        aplicacion.add_handler(CommandHandler("agregar_grupo", self.agregar_usuario_grupo))
        aplicacion.add_handler(CommandHandler("quitar_grupo", self.quitar_usuario_grupo))
        aplicacion.add_handler(CommandHandler("bloquear_usuario", self.bloquear_usuario_sistema))
        aplicacion.add_handler(
            CommandHandler("desbloquear_usuario", self.desbloquear_usuario_sistema)
        )
        aplicacion.add_handler(CommandHandler("eliminar_usuario", self.eliminar_usuario_sistema))
        aplicacion.add_handler(CommandHandler("archivo_info", self.consultar_archivo))
        aplicacion.add_handler(CommandHandler("descargar_archivo", self.descargar_archivo))
        aplicacion.add_handler(CommandHandler("cargar_archivo", self.cargar_archivo))
        aplicacion.add_handler(CommandHandler("aplicaciones", self.mostrar_aplicaciones))
        aplicacion.add_handler(
            CommandHandler("estado_aplicacion", self.consultar_estado_aplicacion)
        )
        aplicacion.add_handler(CommandHandler("desplegar", self.solicitar_despliegue))
        aplicacion.add_handler(
            CommandHandler("revertir_despliegue", self.solicitar_reversion_despliegue)
        )
        aplicacion.add_handler(CommandHandler("identidad", self.obtener_identidad))
        aplicacion.add_handler(CommandHandler("proceso", self.consultar_proceso))
        aplicacion.add_handler(CommandHandler("reiniciar", self.solicitar_reinicio))
        aplicacion.add_handler(CommandHandler("cancelar", self.cancelar))
        aplicacion.add_handler(
            CallbackQueryHandler(
                self.seleccionar_por_boton,
                pattern=r"^seleccionar:[1-9][0-9]{0,18}$",
            )
        )
        aplicacion.add_handler(
            CallbackQueryHandler(
                self.seleccionar_grupo_por_boton,
                pattern=r"^seleccionar_grupo:[1-9][0-9]{0,18}$",
            )
        )
        aplicacion.add_handler(
            CallbackQueryHandler(
                self.resolver_accion_sensible,
                pattern=r"^accion:(confirmar|cancelar):[A-Za-z0-9_-]{8,32}$",
            )
        )
        aplicacion.add_handler(
            CallbackQueryHandler(
                self.resolver_confirmacion_despliegue,
                pattern=r"^despliegue:(confirmar|cancelar):[A-Za-z0-9_-]{8,32}$",
            )
        )
        aplicacion.add_handler(
            CallbackQueryHandler(self.confirmar_host, pattern=r"^alta:[a-f0-9]{16}$")
        )
        aplicacion.add_handler(
            CallbackQueryHandler(
                self.resolver_menu, pattern=r"^menu:[a-f0-9]{16}:[epc]:[0-9]{1,4}$"
            )
        )
        aplicacion.add_handler(MessageHandler(filters.COMMAND, self.comando_desconocido))
        aplicacion.add_error_handler(self.manejar_error)

    async def preparar(self, aplicacion: Application) -> None:
        """Publica el menú de comandos sin incluir secretos en los registros."""

        await aplicacion.bot.set_my_commands(COMANDOS_TELEGRAM)
        registrador.info("Interfaz Telegram iniciada mediante sondeo privado.")

    async def cerrar(self, _: Application) -> None:
        """Libera el motor compartido cuando finaliza el proceso del bot."""

        await self._ia.cerrar()
        await self._motor_base_datos.dispose()
        registrador.info("Interfaz Telegram detenida y conexiones liberadas.")

    async def enviar_mensaje(self, identificador_destino: str, mensaje: str) -> None:
        """Permite reutilizar el canal para notificaciones de hitos posteriores."""

        if self._configuracion.id_propietario_telegram is None or identificador_destino != str(
            self._configuracion.id_propietario_telegram
        ):
            raise ErrorIdentidadMensajeriaNoAutorizada()
        if self._aplicacion is None:
            raise RuntimeError("La interfaz Telegram todavía no está inicializada.")
        await self._aplicacion.bot.send_message(
            chat_id=int(identificador_destino),
            text=mensaje[:LIMITE_MENSAJE_TELEGRAM],
        )

    @staticmethod
    async def _responder(
        actualizacion: Update,
        texto: str,
        teclado: InlineKeyboardMarkup | None = None,
    ) -> None:
        mensaje = actualizacion.effective_message
        if mensaje is not None:
            await mensaje.reply_text(texto[:LIMITE_MENSAJE_TELEGRAM], reply_markup=teclado)

    async def _autorizar(self, actualizacion: Update) -> tuple[int, int, str] | None:
        usuario = actualizacion.effective_user
        conversacion = actualizacion.effective_chat
        if usuario is None or conversacion is None:
            return None
        if conversacion.type != "private":
            await self._responder(
                actualizacion,
                "Por seguridad, Hermes solo atiende conversaciones privadas.",
            )
            return None
        if not self._admitir_solicitud(usuario.id):
            await self._responder(
                actualizacion,
                "Se alcanzó el límite temporal de solicitudes. Inténtalo nuevamente en un minuto.",
            )
            return None
        try:
            nombre = await self._gestor.comprobar_acceso(usuario.id, actualizacion.update_id)
        except ErrorIdentidadMensajeriaNoAutorizada:
            await self._responder(
                actualizacion,
                "Acceso denegado. Tu identificador de Telegram es "
                f"{usuario.id}. Solicita al administrador que lo vincule en Hermes.",
            )
            return None
        return usuario.id, actualizacion.update_id, nombre

    async def _abrir_menu(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        titulo: str,
        opciones: list[tuple[str, ValorMenu]],
        elegir: AccionMenu,
    ) -> None:
        contexto.user_data.pop(CLAVE_MENU, None)
        if not opciones:
            await self._responder(actualizacion, "No hay opciones disponibles para esta operación.")
            return
        menu = MenuTelegram(titulo, opciones, elegir)
        contexto.user_data[CLAVE_MENU] = menu
        pagina = menu.pagina(0)
        if pagina is not None:
            await self._responder(actualizacion, *pagina)

    async def resolver_menu(self, actualizacion: Update, contexto: CallbackContext) -> None:
        consulta = actualizacion.callback_query
        if consulta is None or not isinstance(consulta.data, str):
            return
        await consulta.answer()
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        _, codigo, operacion, numero = consulta.data.split(":")
        menu = contexto.user_data.get(CLAVE_MENU)
        if (
            not isinstance(menu, MenuTelegram)
            or monotonic() > menu.vence_en
            or codigo != menu.codigo
        ):
            await self._responder(
                actualizacion, "Este menú dejó de estar activo. Abre otro con el comando."
            )
            return
        indice = int(numero)
        if operacion == "p":
            pagina = menu.pagina(indice)
            if pagina is not None:
                await consulta.edit_message_text(pagina[0], reply_markup=pagina[1])
        elif operacion == "c":
            contexto.user_data.pop(CLAVE_MENU, None)
            await self._responder(actualizacion, "Menú cancelado.")
        elif operacion == "e" and 0 <= indice < len(menu.opciones):
            contexto.user_data.pop(CLAVE_MENU, None)
            await menu.elegir(actualizacion, contexto, acceso, menu.opciones[indice][1])

    def _admitir_solicitud(self, identificador_telegram: int) -> bool:
        """Acota abuso por identidad y evita crecimiento ilimitado en memoria."""

        ahora = monotonic()
        umbral = ahora - 60
        if (
            identificador_telegram not in self._solicitudes_recientes
            and len(self._solicitudes_recientes) >= MAX_IDENTIDADES_EN_LIMITADOR
        ):
            inactivas = [
                identificador
                for identificador, solicitudes in self._solicitudes_recientes.items()
                if not solicitudes or solicitudes[-1] < umbral
            ]
            for identificador in inactivas:
                self._solicitudes_recientes.pop(identificador, None)
            if len(self._solicitudes_recientes) >= MAX_IDENTIDADES_EN_LIMITADOR:
                return False

        solicitudes = self._solicitudes_recientes.setdefault(identificador_telegram, deque())
        while solicitudes and solicitudes[0] < umbral:
            solicitudes.popleft()
        if len(solicitudes) >= MAX_SOLICITUDES_TELEGRAM_POR_MINUTO:
            return False
        solicitudes.append(ahora)
        return True

    @staticmethod
    def _convertir_entero_acotado(texto: str, maximo: int) -> int | None:
        """Evita conversiones enormes y rechaza signos o caracteres añadidos."""

        if not texto.isascii() or not texto.isdigit() or len(texto) > len(str(maximo)):
            return None
        valor = int(texto)
        return valor if 1 <= valor <= maximo else None

    @staticmethod
    def _texto_ayuda() -> str:
        return (
            "Comandos disponibles:\n"
            "/tutorial — descargar la guía completa con ejemplos (.md)\n"
            "/ia — ejecutar Codex CLI local con modelo y esfuerzo elegidos\n"
            "/servidores — listar y elegir un servidor\n"
            "/registrar_servidor — añadir una VPS por SSH\n"
            "/grupos — listar y elegir un grupo\n"
            "/seleccionar [id] — elegir un servidor\n"
            "/seleccionar_grupo [id] — elegir un grupo\n"
            "/seleccionar_todos — elegir todos los servidores activos\n"
            "/seleccion — mostrar la selección actual\n"
            "/diagnostico — consultar estado, recursos y sistema\n"
            "/capacidad · /procesos [limite] · /puertos [limite]\n"
            "/alertas [activa|recuperada|todas] · /monitoreo [cpu ram disco [servicios...]]\n"
            "/servicios_fallidos · /eventos [limite]\n"
            "/detener_proceso <pid> <identidad_inicio> [forzar]\n"
            "/servicio [nombre] — elegir y consultar un servicio\n"
            "/iniciar_servicio [nombre] — iniciar con confirmación\n"
            "/detener_servicio [nombre] — detener con confirmación\n"
            "/reiniciar_servicio [nombre] — reiniciar con confirmación\n"
            "/usuarios — listar cuentas locales y grupos\n"
            "/crear_usuario <cuenta> [nombre] — crear deshabilitada\n"
            "/agregar_grupo [cuenta grupo] — agregar a un grupo\n"
            "/quitar_grupo [cuenta grupo] — quitar de un grupo\n"
            "/bloquear_usuario [cuenta] — bloquear con confirmación\n"
            "/desbloquear_usuario [cuenta] — habilitar con confirmación\n"
            "/eliminar_usuario [cuenta] — eliminar con confirmación\n"
            "/archivo_info <ruta> — consultar un archivo remoto permitido\n"
            "/descargar_archivo <ruta> — recibir un archivo remoto\n"
            "/cargar_archivo <ruta> — responder a un documento para cargarlo\n"
            "/aplicaciones — listar aplicaciones administradas\n"
            "/estado_aplicacion — elegir aplicación y consultar su estado\n"
            "/desplegar — elegir aplicación e instalar con confirmación\n"
            "/revertir_despliegue — elegir despliegue y restaurar con confirmación\n"
            "/identidad — consultar usuario remoto y equipo\n"
            "/proceso [pid] — elegir y consultar un proceso\n"
            "/reiniciar — solicitar un reinicio confirmado\n"
            "/cancelar — cancelar una confirmación pendiente\n"
            "/limpiar — borrar mensajes recientes del chat privado\n"
            "/ayuda — mostrar esta ayuda"
        )

    async def iniciar(self, actualizacion: Update, _: CallbackContext) -> None:
        """Da la bienvenida únicamente después de resolver el vínculo persistente."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        await self._responder(
            actualizacion,
            f"Bienvenido a Hermes, {acceso[2]}.\n\n{self._texto_ayuda()}",
        )

    async def mostrar_ayuda(self, actualizacion: Update, _: CallbackContext) -> None:
        """Muestra exclusivamente operaciones ya incorporadas al backend."""

        if await self._autorizar(actualizacion) is not None:
            await self._responder(actualizacion, self._texto_ayuda())

    async def limpiar_chat(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Intenta borrar los mensajes recientes del chat privado autorizado."""

        if await self._autorizar(actualizacion) is None:
            return
        if contexto.args:
            await self._responder(actualizacion, "Envía /limpiar sin argumentos.")
            return
        mensaje = actualizacion.effective_message
        chat = actualizacion.effective_chat
        if mensaje is None or chat is None:
            return

        ultimo = mensaje.message_id
        anterior = max(0, ultimo - MAX_MENSAJES_LIMPIEZA_TELEGRAM)
        lotes = [list(range(ultimo, anterior, -1))]
        aceptado = False
        for _ in range(MAX_LOTES_LIMPIEZA_TELEGRAM):
            if not lotes:
                break
            ids = lotes.pop()
            try:
                aceptado = (
                    await contexto.bot.delete_messages(chat_id=chat.id, message_ids=ids) or aceptado
                )
            except BadRequest:
                # Un mensaje antiguo o protegido puede impedir el borrado del lote.
                if len(ids) > 1:
                    mitad = len(ids) // 2
                    lotes.extend((ids[mitad:], ids[:mitad]))
            except TelegramError:
                lotes.append(ids)
                break
        if lotes or not aceptado:
            await self._responder(
                actualizacion,
                "Telegram no pudo completar la limpieza. Solo permite borrar mensajes elegibles "
                "de las últimas 48 horas.",
            )

    async def enviar_tutorial(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Entrega el recurso incluido con la aplicación solo después de autorizar."""

        if await self._autorizar(actualizacion) is None:
            return
        if contexto.args:
            await self._responder(actualizacion, "Uso correcto: /tutorial.")
            return
        mensaje = actualizacion.effective_message
        if mensaje is None:
            return
        recurso = files("aplicacion.interfaces.telegram").joinpath("recursos/tutorial_telegram.md")
        try:
            contenido = await to_thread(recurso.read_bytes)
        except OSError:
            registrador.error("El tutorial incluido con Hermes no está disponible.")
            await self._responder(
                actualizacion, "El tutorial no está disponible. Revisa la instalación de Hermes."
            )
            return
        await mensaje.reply_document(
            document=BytesIO(contenido),
            filename="tutorial_hermes.md",
            caption="Tutorial completo de Hermes: comandos, ejemplos, requisitos y solución de problemas.",
        )

    async def mostrar_servidores(
        self,
        actualizacion: Update,
        _: CallbackContext,
    ) -> None:
        """Lista servidores activos como botones de selección."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        try:
            servidores = await self._gestor.consultar_servidores(acceso[0], acceso[1])
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar servidores: {error.mensaje}"
            )
            return
        if not servidores:
            await self._responder(actualizacion, "No hay servidores activos disponibles.")
            return
        botones = [
            [
                InlineKeyboardButton(
                    f"{servidor.id_servidor} · {servidor.nombre[:40]}",
                    callback_data=f"seleccionar:{servidor.id_servidor}",
                )
            ]
            for servidor in servidores
        ]
        await self._responder(
            actualizacion,
            "Selecciona un servidor activo:",
            InlineKeyboardMarkup(botones),
        )

    async def registrar_servidor(self, actualizacion: Update, contexto: CallbackContext) -> None:
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        contexto.user_data.pop(CLAVE_ALTA_SERVIDOR, None)
        argumentos = contexto.args or []
        try:
            if len(argumentos) == 4:
                datos = interpretar_registro_simple(argumentos)
                alta = await self._gestor.iniciar_registro(acceso[0], acceso[1], datos)
                pendiente = AltaPendiente(
                    alta, secrets.token_hex(8), self._vence_alta(), alta.conocida
                )
                contexto.user_data[CLAVE_ALTA_SERVIDOR] = pendiente
                if alta.conocida:
                    await self._pedir_contrasena(actualizacion, pendiente)
                else:
                    await self._responder(
                        actualizacion,
                        f"Primera conexión a {datos.direccion}. Comprueba esta huella en tu VPS.\n"
                        f"{alta.datos.huella_clave_host}",
                        InlineKeyboardMarkup(
                            [
                                [
                                    InlineKeyboardButton(
                                        "Confiar y continuar",
                                        callback_data=f"alta:{pendiente.codigo_aleatorio}",
                                    )
                                ]
                            ]
                        ),
                    )
                return
            datos = interpretar_registro(argumentos)
            servidor = await self._gestor.registrar_servidor(acceso[0], acceso[1], datos)
        except ValueError:
            await self._responder(
                actualizacion,
                f"/registrar_servidor {ARGUMENTOS_REGISTRO}\n"
                f"Ejemplo /registrar_servidor {EJEMPLO_REGISTRO}\n"
                "Luego te pediré la contraseña SSH.",
            )
            return
        except ErrorHermes as error:
            await self._responder(actualizacion, f"No fue posible registrar: {error.mensaje}")
            return
        await self._responder(
            actualizacion,
            f"Servidor {servidor.nombre} verificado y registrado con ID {servidor.id_servidor}. "
            f"Usa /seleccionar {servidor.id_servidor}.",
        )

    def _vence_alta(self) -> float:
        return monotonic() + self._configuracion.tiempo_confirmacion_telegram_segundos

    async def _pedir_contrasena(self, actualizacion: Update, pendiente: AltaPendiente) -> None:
        mensaje = actualizacion.effective_message
        if mensaje is None:
            return
        aviso = await mensaje.reply_text(
            f"{PEDIR_CONTRASENA}{pendiente.ssh.datos.nombre}.",
            reply_markup=ForceReply(input_field_placeholder="Contraseña SSH"),
        )
        pendiente.id_solicitud_contrasena = aviso.message_id

    async def confirmar_host(self, actualizacion: Update, contexto: CallbackContext) -> None:
        consulta = actualizacion.callback_query
        if consulta is None:
            return
        await consulta.answer()
        if await self._autorizar(actualizacion) is None:
            return
        pendiente = contexto.user_data.get(CLAVE_ALTA_SERVIDOR)
        if (
            pendiente is None
            or pendiente.confirmada
            or pendiente.vence_en < monotonic()
            or consulta.data != f"alta:{pendiente.codigo_aleatorio}"
        ):
            await self._responder(actualizacion, "El alta caducó o ya está confirmada.")
            return
        pendiente.confirmada = True
        pendiente.vence_en = self._vence_alta()
        await self._pedir_contrasena(actualizacion, pendiente)

    async def recibir_contrasena_ssh(
        self, actualizacion: Update, contexto: CallbackContext
    ) -> None:
        mensaje = actualizacion.effective_message
        chat = actualizacion.effective_chat
        if mensaje is None or chat is None:
            return
        if chat.type == "private":
            with suppress(TelegramError):
                await mensaje.delete()
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        pendiente = contexto.user_data.get(CLAVE_ALTA_SERVIDOR)
        if pendiente is None or pendiente.vence_en < monotonic():
            contexto.user_data.pop(CLAVE_ALTA_SERVIDOR, None)
            await self._responder(actualizacion, "Primero usa /registrar_servidor.")
            return
        aviso = mensaje.reply_to_message
        if (
            not pendiente.confirmada
            or aviso is None
            or aviso.message_id != pendiente.id_solicitud_contrasena
        ):
            await self._responder(actualizacion, "Responde al último aviso de registro de Hermes.")
            return
        if not mensaje.text:
            await self._pedir_contrasena(actualizacion, pendiente)
            return
        contexto.user_data.pop(CLAVE_ALTA_SERVIDOR, None)
        try:
            servidor = await self._gestor.finalizar_registro(
                acceso[0], acceso[1], pendiente.ssh, mensaje.text
            )
        except ErrorHermes as error:
            await self._responder(actualizacion, f"No fue posible registrar: {error.mensaje}")
            return
        await self._responder(
            actualizacion,
            f"Servidor {servidor.nombre} registrado. Usa /seleccionar {servidor.id_servidor}.",
        )

    async def mostrar_grupos(
        self,
        actualizacion: Update,
        _: CallbackContext,
    ) -> None:
        """Lista grupos como botones sin resolver sus miembros en el bot."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        try:
            grupos = await self._gestor.consultar_grupos(acceso[0], acceso[1])
        except ErrorHermes as error:
            await self._responder(
                actualizacion,
                f"No fue posible consultar grupos: {error.mensaje}",
            )
            return
        if not grupos:
            await self._responder(actualizacion, "No hay grupos registrados.")
            return
        botones = [
            [
                InlineKeyboardButton(
                    f"{grupo.id_grupo} · {grupo.nombre[:40]} ({len(grupo.servidores)})",
                    callback_data=f"seleccionar_grupo:{grupo.id_grupo}",
                )
            ]
            for grupo in grupos
        ]
        await self._responder(
            actualizacion,
            "Selecciona un grupo de servidores:",
            InlineKeyboardMarkup(botones),
        )

    @staticmethod
    def _guardar_seleccion(
        contexto: CallbackContext,
        seleccion: SeleccionServidores,
    ) -> None:
        """Conserva el selector común y mantiene compatibilidad con la clave individual."""

        contexto.user_data[CLAVE_SELECCION_SERVIDORES] = seleccion
        ids = seleccion.ids_servidores
        if ids is not None and len(ids) == 1:
            contexto.user_data[CLAVE_SERVIDOR_SELECCIONADO] = ids[0]
        else:
            contexto.user_data.pop(CLAVE_SERVIDOR_SELECCIONADO, None)
        contexto.user_data.pop(CLAVE_CONFIRMACION_ACCION, None)
        contexto.user_data.pop(CLAVE_CONFIRMACION_DESPLIEGUE, None)

    @staticmethod
    def _obtener_seleccion(contexto: CallbackContext) -> SeleccionServidores | None:
        seleccion = contexto.user_data.get(CLAVE_SELECCION_SERVIDORES)
        if isinstance(seleccion, SeleccionServidores):
            return seleccion
        id_servidor = contexto.user_data.get(CLAVE_SERVIDOR_SELECCIONADO)
        if isinstance(id_servidor, int) and not isinstance(id_servidor, bool):
            return SeleccionServidores(ids_servidores=[id_servidor])
        return None

    async def _preparar_operacion_archivo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> tuple[tuple[int, int, str], int] | None:
        """Exige un único servidor porque una transferencia produce un archivo."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return None
        seleccion = self._obtener_seleccion(contexto)
        ids = seleccion.ids_servidores if seleccion is not None else None
        if ids is None or len(ids) != 1:
            await self._responder(
                actualizacion,
                "Selecciona un único servidor antes de administrar archivos.",
            )
            return None
        return acceso, ids[0]

    async def consultar_archivo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Muestra metadatos SFTP sin descargar contenido."""

        preparado = await self._preparar_operacion_archivo(actualizacion, contexto)
        if preparado is None:
            return
        ruta = " ".join(contexto.args).strip()
        if not ruta:
            await self._responder(actualizacion, "Uso correcto: /archivo_info <ruta>.")
            return
        acceso, id_servidor = preparado
        try:
            informacion = await self._gestor.consultar_informacion_archivo(
                acceso[0], acceso[1], id_servidor, ruta
            )
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar el archivo: {error.mensaje}"
            )
            return
        modificado = (
            informacion.modificado_en.isoformat()
            if informacion.modificado_en is not None
            else "No disponible"
        )
        tamano = (
            str(informacion.tamano_bytes)
            if informacion.tamano_bytes is not None
            else "No disponible"
        )
        await self._responder(
            actualizacion,
            f"Servidor: {informacion.nombre_servidor}\n"
            f"Archivo: {informacion.nombre_archivo}\n"
            f"Tipo: {informacion.tipo}\n"
            f"Tamaño: {tamano} bytes\n"
            f"Modificado: {modificado}",
        )

    async def descargar_archivo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Entrega como documento un archivo remoto previamente autorizado."""

        preparado = await self._preparar_operacion_archivo(actualizacion, contexto)
        if preparado is None:
            return
        ruta = " ".join(contexto.args).strip()
        if not ruta:
            await self._responder(actualizacion, "Uso correcto: /descargar_archivo <ruta>.")
            return
        acceso, id_servidor = preparado
        try:
            descarga = await self._gestor.descargar_archivo(acceso[0], acceso[1], id_servidor, ruta)
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible descargar el archivo: {error.mensaje}"
            )
            return
        mensaje = actualizacion.effective_message
        if mensaje is None:
            return
        flujo = BytesIO(descarga.contenido)
        flujo.name = descarga.nombre_archivo
        await mensaje.reply_document(
            document=flujo,
            filename=descarga.nombre_archivo,
            caption="Archivo descargado de forma segura por Hermes.",
        )

    async def cargar_archivo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Carga el documento respondido usando siempre creación exclusiva."""

        preparado = await self._preparar_operacion_archivo(actualizacion, contexto)
        if preparado is None:
            return
        ruta = " ".join(contexto.args).strip()
        mensaje = actualizacion.effective_message
        documento = (
            mensaje.reply_to_message.document
            if mensaje is not None and mensaje.reply_to_message is not None
            else None
        )
        if not ruta or documento is None:
            await self._responder(
                actualizacion,
                "Responde a un documento con: /cargar_archivo <ruta_remota>.",
            )
            return
        limite = self._configuracion.limite_archivo_transferencia_bytes
        if documento.file_size is None or documento.file_size > limite:
            await self._responder(
                actualizacion,
                f"El documento debe informar un tamaño no mayor que {limite} bytes.",
            )
            return
        acceso, id_servidor = preparado
        try:
            archivo_telegram = await documento.get_file()
            contenido = bytes(await archivo_telegram.download_as_bytearray())
            if len(contenido) > limite:
                await self._responder(actualizacion, "El documento supera el límite permitido.")
                return
            resultado = await self._gestor.cargar_archivo(
                acceso[0], acceso[1], id_servidor, ruta, contenido
            )
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible cargar el archivo: {error.mensaje}"
            )
            return
        await self._responder(
            actualizacion,
            f"Archivo cargado en {resultado.nombre_servidor}: "
            f"{resultado.tamano_bytes} bytes. No se sobrescribió ningún archivo.",
        )

    async def mostrar_aplicaciones(
        self,
        actualizacion: Update,
        _: CallbackContext,
    ) -> None:
        """Lista instancias administradas sin exponer rutas ni respaldos."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        try:
            aplicaciones = await self._gestor.consultar_aplicaciones(acceso[0], acceso[1])
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar aplicaciones: {error.mensaje}"
            )
            return
        if not aplicaciones:
            await self._responder(actualizacion, "No hay aplicaciones administradas registradas.")
            return
        lineas = ["Aplicaciones administradas:"]
        for aplicacion in aplicaciones:
            version = aplicacion.version_actual or "sin despliegue"
            lineas.append(
                f"{aplicacion.id_aplicacion_administrada} · {aplicacion.nombre} · "
                f"servidor {aplicacion.id_servidor} · {version}"
            )
        await self._responder(actualizacion, "\n".join(lineas))

    async def consultar_estado_aplicacion(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Muestra el estado normalizado del archivo y servicio opcional."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        if not contexto.args:
            await self._menu_aplicaciones(
                actualizacion,
                contexto,
                acceso,
                "Elige una aplicación para consultar su estado.",
                self._estado_aplicacion_elegida,
            )
            return
        id_aplicacion = (
            self._convertir_entero_acotado(contexto.args[0], MAX_ID_SERVIDOR)
            if len(contexto.args) == 1
            else None
        )
        if id_aplicacion is None:
            await self._responder(
                actualizacion, "Uso correcto: /estado_aplicacion <id_aplicacion>."
            )
            return
        await self._estado_aplicacion_elegida(actualizacion, contexto, acceso, id_aplicacion)

    async def _menu_aplicaciones(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: AccesoTelegram,
        titulo: str,
        elegir: AccionMenu,
        *,
        solo_activas: bool = False,
    ) -> None:
        try:
            aplicaciones = await self._gestor.consultar_aplicaciones(acceso[0], acceso[1])
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar aplicaciones: {error.mensaje}"
            )
            return
        opciones = [
            (
                f"{app.nombre} · {app.nombre_servidor} · {app.version_actual or 'sin versión'}",
                app.id_aplicacion_administrada,
            )
            for app in aplicaciones
            if not solo_activas or app.activo
        ]
        await self._abrir_menu(actualizacion, contexto, titulo, opciones, elegir)

    async def _estado_aplicacion_elegida(
        self,
        actualizacion: Update,
        _: CallbackContext,
        acceso: AccesoTelegram,
        aplicacion: ValorMenu,
    ) -> None:
        try:
            estado = await self._gestor.consultar_estado_aplicacion(
                acceso[0], acceso[1], int(aplicacion)
            )
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar la aplicación: {error.mensaje}"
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
            actualizacion,
            f"Aplicación: {estado.nombre_aplicacion}\n"
            f"Servidor: {estado.nombre_servidor}\n"
            f"Sistema: {estado.sistema_operativo.value}\n"
            f"Versión: {estado.version_actual or 'sin despliegue'}\n"
            f"Estado: {estado.estado}\n"
            f"Integridad: {integridad}\n"
            f"Servicio: {servicio}",
        )

    async def solicitar_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Valida una versión y solicita confirmación de un solo uso."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        contexto.user_data.pop(CLAVE_DATOS_DESPLIEGUE, None)
        if not contexto.args:
            await self._menu_aplicaciones(
                actualizacion,
                contexto,
                acceso,
                "Elige la aplicación que quieres desplegar.",
                self._pedir_datos_despliegue,
                solo_activas=True,
            )
            return
        id_aplicacion = (
            self._convertir_entero_acotado(contexto.args[0], MAX_ID_SERVIDOR)
            if len(contexto.args) >= 3
            else None
        )
        if id_aplicacion is None:
            await self._responder(
                actualizacion,
                "Uso correcto: /desplegar <id_aplicacion> <version> <ruta_artefacto>.",
            )
            return
        await self._preparar_despliegue(
            actualizacion,
            contexto,
            acceso,
            id_aplicacion,
            contexto.args[1],
            " ".join(contexto.args[2:]),
        )

    async def _pedir_datos_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        _: AccesoTelegram,
        aplicacion: ValorMenu,
    ) -> None:
        mensaje = actualizacion.effective_message
        if mensaje is None:
            return
        aviso = await mensaje.reply_text(
            f"{TEXTO_DATOS_DESPLIEGUE}la aplicación elegida.\n"
            "Ejemplo 1.0.0 /srv/hermes/artefactos/api.bin",
            reply_markup=ForceReply(input_field_placeholder="Versión y ruta absoluta"),
        )
        contexto.user_data[CLAVE_DATOS_DESPLIEGUE] = DatosDesplieguePendientes(
            int(aplicacion), aviso.message_id
        )

    async def recibir_datos_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        acceso = await self._autorizar(actualizacion)
        mensaje = actualizacion.effective_message
        if acceso is None or mensaje is None:
            return
        pendiente = contexto.user_data.get(CLAVE_DATOS_DESPLIEGUE)
        aviso = mensaje.reply_to_message
        if (
            not isinstance(pendiente, DatosDesplieguePendientes)
            or monotonic() > pendiente.vence_en
            or aviso is None
            or aviso.message_id != pendiente.id_mensaje
        ):
            await self._responder(
                actualizacion, "La solicitud dejó de estar activa. Usa /desplegar."
            )
            return
        datos = (mensaje.text or "").split(maxsplit=1)
        if len(datos) != 2:
            await self._responder(
                actualizacion, "Responde al aviso con la versión y la ruta absoluta."
            )
            return
        await self._preparar_despliegue(
            actualizacion, contexto, acceso, pendiente.id_aplicacion, datos[0], datos[1]
        )

    async def _preparar_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: AccesoTelegram,
        id_aplicacion: int,
        version: str,
        ruta: str,
    ) -> None:
        try:
            datos = SolicitudDespliegue(
                version=version,
                ruta_artefacto=ruta,
            )
            aplicacion = await self._gestor.comprobar_despliegue(
                acceso[0], acceso[1], id_aplicacion, datos
            )
        except ValidationError:
            await self._responder(actualizacion, "La versión o ruta del artefacto no es válida.")
            return
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No se puede solicitar el despliegue: {error.mensaje}"
            )
            return
        contexto.user_data.pop(CLAVE_DATOS_DESPLIEGUE, None)
        await self._crear_confirmacion_despliegue(
            actualizacion,
            contexto,
            ConfirmacionDespliegue(
                operacion="desplegar",
                id_aplicacion=id_aplicacion,
                id_despliegue=None,
                solicitud=datos,
                codigo_aleatorio=secrets.token_urlsafe(9),
                vence_en=monotonic() + self._configuracion.tiempo_confirmacion_telegram_segundos,
            ),
            f"instalar la versión {datos.version} de {aplicacion.nombre}",
        )

    async def solicitar_reversion_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Comprueba el historial vigente antes de mostrar la confirmación."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        if not contexto.args:
            await self._menu_aplicaciones(
                actualizacion,
                contexto,
                acceso,
                "Elige la aplicación que quieres revertir.",
                self._mostrar_reversiones,
                solo_activas=True,
            )
            return
        ids = (
            [self._convertir_entero_acotado(valor, MAX_ID_SERVIDOR) for valor in contexto.args]
            if len(contexto.args) == 2
            else []
        )
        if len(ids) != 2 or any(identificador is None for identificador in ids):
            await self._responder(
                actualizacion,
                "Uso correcto: /revertir_despliegue <id_aplicacion> <id_despliegue>.",
            )
            return
        id_aplicacion, id_despliegue = ids
        if id_aplicacion is None or id_despliegue is None:
            return
        await self._preparar_reversion(
            actualizacion, contexto, acceso, id_aplicacion, id_despliegue
        )

    async def _mostrar_reversiones(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: AccesoTelegram,
        aplicacion: ValorMenu,
    ) -> None:
        id_aplicacion = int(aplicacion)
        try:
            despliegues = await self._gestor.consultar_despliegues_revertibles(
                acceso[0], acceso[1], id_aplicacion
            )
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar despliegues: {error.mensaje}"
            )
            return

        async def elegir(
            actualizacion: Update,
            contexto: CallbackContext,
            acceso: AccesoTelegram,
            despliegue: ValorMenu,
        ) -> None:
            await self._preparar_reversion(
                actualizacion, contexto, acceso, id_aplicacion, int(despliegue)
            )

        opciones = [
            (
                f"{item.version} → {item.version_anterior or 'estado inicial'}",
                item.id_despliegue_aplicacion,
            )
            for item in despliegues
        ]
        await self._abrir_menu(
            actualizacion, contexto, "Elige el despliegue que quieres revertir.", opciones, elegir
        )

    async def _preparar_reversion(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: AccesoTelegram,
        id_aplicacion: int,
        id_despliegue: int,
    ) -> None:
        try:
            aplicacion = await self._gestor.comprobar_reversion_despliegue(
                acceso[0], acceso[1], id_aplicacion, id_despliegue
            )
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No se puede solicitar la reversión: {error.mensaje}"
            )
            return
        await self._crear_confirmacion_despliegue(
            actualizacion,
            contexto,
            ConfirmacionDespliegue(
                operacion="revertir",
                id_aplicacion=id_aplicacion,
                id_despliegue=id_despliegue,
                solicitud=None,
                codigo_aleatorio=secrets.token_urlsafe(9),
                vence_en=monotonic() + self._configuracion.tiempo_confirmacion_telegram_segundos,
            ),
            f"restaurar la versión anterior de {aplicacion.nombre}",
        )

    async def _crear_confirmacion_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        confirmacion: ConfirmacionDespliegue,
        descripcion: str,
    ) -> None:
        contexto.user_data.pop(CLAVE_CONFIRMACION_ACCION, None)
        contexto.user_data[CLAVE_CONFIRMACION_DESPLIEGUE] = confirmacion
        teclado = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "Confirmar",
                        callback_data=(f"despliegue:confirmar:{confirmacion.codigo_aleatorio}"),
                    ),
                    InlineKeyboardButton(
                        "Cancelar",
                        callback_data=(f"despliegue:cancelar:{confirmacion.codigo_aleatorio}"),
                    ),
                ]
            ]
        )
        await self._responder(
            actualizacion,
            f"¿Confirmas {descripcion}? La confirmación caduca pronto.",
            teclado,
        )

    async def resolver_confirmacion_despliegue(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Consume el desafío y ejecuta una única operación ligada."""

        consulta = actualizacion.callback_query
        if consulta is None or not isinstance(consulta.data, str):
            return
        await consulta.answer()
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        _, decision, codigo = consulta.data.split(":", maxsplit=2)
        pendiente = contexto.user_data.pop(CLAVE_CONFIRMACION_DESPLIEGUE, None)
        if (
            not isinstance(pendiente, ConfirmacionDespliegue)
            or monotonic() > pendiente.vence_en
            or not compare_digest(codigo, pendiente.codigo_aleatorio)
        ):
            await self._responder(actualizacion, "La confirmación no es válida o ha caducado.")
            return
        if decision == "cancelar":
            await self._responder(actualizacion, "Operación cancelada.")
            return
        try:
            if pendiente.operacion == "desplegar" and pendiente.solicitud is not None:
                resultado = await self._gestor.desplegar_aplicacion(
                    acceso[0],
                    acceso[1],
                    pendiente.id_aplicacion,
                    pendiente.solicitud.model_copy(update={"confirmar": True}),
                )
                texto = (
                    f"Despliegue completado. Aplicación {resultado.id_aplicacion_administrada}, "
                    f"versión {resultado.version}."
                )
            elif pendiente.operacion == "revertir" and pendiente.id_despliegue is not None:
                resultado = await self._gestor.revertir_despliegue(
                    acceso[0],
                    acceso[1],
                    pendiente.id_aplicacion,
                    pendiente.id_despliegue,
                )
                texto = (
                    f"Reversión completada. La aplicación {resultado.id_aplicacion_administrada} "
                    f"restauró la versión {resultado.version_anterior or 'inicial'}."
                )
            else:
                await self._responder(
                    actualizacion, "La confirmación no contiene una operación válida."
                )
                return
        except ErrorHermes as error:
            await self._responder(actualizacion, f"La operación no se completó: {error.mensaje}")
            return
        await self._responder(actualizacion, texto)

    async def _seleccionar(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        id_servidor: int,
        acceso: tuple[int, int, str],
    ) -> None:
        try:
            servidor = await self._gestor.consultar_servidor(
                acceso[0],
                acceso[1],
                id_servidor,
            )
        except ErrorHermes as error:
            await self._responder(actualizacion, f"No fue posible seleccionar: {error.mensaje}")
            return
        self._guardar_seleccion(
            contexto,
            SeleccionServidores(ids_servidores=[servidor.id_servidor]),
        )
        await self._responder(
            actualizacion,
            f"Servidor seleccionado: {servidor.nombre} (id {servidor.id_servidor}).",
        )

    async def seleccionar_por_comando(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Selecciona por identificador entero, sin aceptar texto adicional."""

        if not contexto.args:
            await self.mostrar_servidores(actualizacion, contexto)
            return
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        id_servidor = (
            self._convertir_entero_acotado(contexto.args[0], MAX_ID_SERVIDOR)
            if len(contexto.args) == 1
            else None
        )
        if id_servidor is None:
            await self._responder(actualizacion, "Uso correcto: /seleccionar <id>.")
            return
        await self._seleccionar(actualizacion, contexto, id_servidor, acceso)

    async def _seleccionar_grupo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        id_grupo: int,
        acceso: tuple[int, int, str],
    ) -> None:
        seleccion = SeleccionServidores(id_grupo=id_grupo)
        try:
            cantidad = await self._gestor.comprobar_seleccion_multiple(
                acceso[0],
                acceso[1],
                seleccion,
            )
        except ErrorHermes as error:
            await self._responder(actualizacion, f"No fue posible seleccionar: {error.mensaje}")
            return
        self._guardar_seleccion(contexto, seleccion)
        await self._responder(
            actualizacion,
            f"Grupo seleccionado: id {id_grupo}, {cantidad} servidor(es).",
        )

    async def seleccionar_grupo_por_comando(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Selecciona un grupo validado a partir de un identificador exacto."""

        if not contexto.args:
            await self.mostrar_grupos(actualizacion, contexto)
            return
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        id_grupo = (
            self._convertir_entero_acotado(contexto.args[0], MAX_ID_SERVIDOR)
            if len(contexto.args) == 1
            else None
        )
        if id_grupo is None:
            await self._responder(actualizacion, "Uso correcto: /seleccionar_grupo <id>.")
            return
        await self._seleccionar_grupo(actualizacion, contexto, id_grupo, acceso)

    async def seleccionar_grupo_por_boton(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Acepta únicamente el identificador de grupo validado por el patrón del botón."""

        consulta = actualizacion.callback_query
        if consulta is None or not isinstance(consulta.data, str):
            return
        await consulta.answer()
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        id_grupo = self._convertir_entero_acotado(
            consulta.data.partition(":")[2],
            MAX_ID_SERVIDOR,
        )
        if id_grupo is None:
            await self._responder(actualizacion, "La selección recibida no es válida.")
            return
        await self._seleccionar_grupo(actualizacion, contexto, id_grupo, acceso)

    async def seleccionar_todos(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Selecciona dinámicamente todos los servidores activos autorizados."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        if contexto.args:
            await self._responder(actualizacion, "Uso correcto: /seleccionar_todos.")
            return
        seleccion = SeleccionServidores(todos=True)
        try:
            cantidad = await self._gestor.comprobar_seleccion_multiple(
                acceso[0],
                acceso[1],
                seleccion,
            )
        except ErrorHermes as error:
            await self._responder(actualizacion, f"No fue posible seleccionar: {error.mensaje}")
            return
        self._guardar_seleccion(contexto, seleccion)
        await self._responder(
            actualizacion,
            f"Selección activa: todos los servidores activos ({cantidad}).",
        )

    async def seleccionar_por_boton(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Procesa únicamente datos de botón con el patrón registrado."""

        consulta = actualizacion.callback_query
        if consulta is None or not isinstance(consulta.data, str):
            return
        await consulta.answer()
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        id_servidor = self._convertir_entero_acotado(
            consulta.data.partition(":")[2],
            MAX_ID_SERVIDOR,
        )
        if id_servidor is None:
            await self._responder(actualizacion, "La selección recibida no es válida.")
            return
        await self._seleccionar(actualizacion, contexto, id_servidor, acceso)

    async def mostrar_seleccion(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Vuelve a validar la selección antes de mostrarla."""

        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        seleccion = self._obtener_seleccion(contexto)
        if seleccion is None:
            await self._responder(actualizacion, "No hay servidores seleccionados.")
            return
        ids = seleccion.ids_servidores
        if ids is None or len(ids) != 1:
            try:
                cantidad = await self._gestor.comprobar_seleccion_multiple(
                    acceso[0],
                    acceso[1],
                    seleccion,
                )
            except ErrorHermes as error:
                contexto.user_data.pop(CLAVE_SELECCION_SERVIDORES, None)
                await self._responder(
                    actualizacion,
                    f"La selección dejó de estar disponible: {error.mensaje}",
                )
                return
            descripcion = (
                f"Grupo seleccionado: id {seleccion.id_grupo}"
                if seleccion.id_grupo is not None
                else "Selección: todos los servidores activos"
            )
            await self._responder(
                actualizacion,
                f"{descripcion}\nServidores incluidos ahora: {cantidad}.",
            )
            return
        id_servidor = ids[0]
        try:
            servidor = await self._gestor.consultar_servidor(acceso[0], acceso[1], id_servidor)
        except ErrorHermes as error:
            contexto.user_data.pop(CLAVE_SERVIDOR_SELECCIONADO, None)
            contexto.user_data.pop(CLAVE_SELECCION_SERVIDORES, None)
            await self._responder(
                actualizacion, f"La selección dejó de estar disponible: {error.mensaje}"
            )
            return
        await self._responder(actualizacion, self._formatear_servidor(servidor))

    @staticmethod
    def _formatear_sistema(sistema: SistemaOperativo) -> str:
        return "Linux" if sistema is SistemaOperativo.LINUX else "Windows Server"

    def _formatear_servidor(self, servidor: ServidorResumen) -> str:
        return (
            f"Servidor: {servidor.nombre}\n"
            f"Identificador: {servidor.id_servidor}\n"
            f"Sistema: {self._formatear_sistema(servidor.sistema_operativo)}\n"
            "Estado en inventario: Activo"
        )

    async def _ejecutar_accion(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        codigo_accion: str,
        datos: SolicitudEjecucionAccion,
        *,
        seleccion: SeleccionServidores | None = None,
        acceso: AccesoTelegram | None = None,
    ) -> None:
        acceso = acceso or await self._autorizar(actualizacion)
        if acceso is None:
            return
        seleccion = seleccion or self._obtener_seleccion(contexto)
        if seleccion is None:
            await self._responder(
                actualizacion,
                "Selecciona primero un servidor, un grupo o todos los servidores.",
            )
            return
        try:
            ids = seleccion.ids_servidores
            if ids is not None and len(ids) == 1:
                resultado = await self._gestor.ejecutar_accion(
                    acceso[0],
                    acceso[1],
                    ids[0],
                    codigo_accion,
                    datos,
                )
            else:
                resultado_multiple = await self._gestor.ejecutar_accion_multiple(
                    acceso[0],
                    acceso[1],
                    codigo_accion,
                    SolicitudEjecucionMultiple(
                        seleccion=seleccion,
                        parametros=datos.parametros,
                        confirmar=datos.confirmar,
                    ),
                )
        except ErrorHermes as error:
            if codigo_accion == "obtener_diagnostico":
                await self._responder(
                    actualizacion,
                    "Estado: No disponible\n"
                    f"Detalle: No fue posible obtener el diagnóstico: {error.mensaje}",
                )
            else:
                await self._responder(
                    actualizacion,
                    f"La operación no se completó: {error.mensaje}",
                )
            return
        if ids is not None and len(ids) == 1:
            if resultado.accion in ACCIONES_OPERACION:
                texto = f"Servidor: {resultado.nombre_servidor}\n" + formatear_operacion(
                    resultado.accion.value, resultado.datos
                )
                for mensaje in dividir_texto(texto, LIMITE_MENSAJE_TELEGRAM):
                    await self._responder(actualizacion, mensaje)
            elif resultado.accion.value == "listar_usuarios_sistema":
                for mensaje in formatear_listado_usuarios(
                    resultado.nombre_servidor,
                    resultado.sistema_operativo,
                    resultado.datos,
                    LIMITE_MENSAJE_TELEGRAM,
                ):
                    await self._responder(actualizacion, mensaje)
            else:
                await self._responder(actualizacion, self._formatear_resultado(resultado))
        else:
            for mensaje in self._formatear_resultado_multiple(resultado_multiple):
                await self._responder(actualizacion, mensaje)

    def _formatear_resultado_multiple(
        self,
        resultado: ResultadoAccionMultipleRespuesta,
    ) -> list[str]:
        """Genera mensajes acotados sin omitir el resultado de ningún servidor."""

        encabezado = (
            f"Acción múltiple: {resultado.accion.value}\n"
            f"Completados: {resultado.servidores_completados} · "
            f"Fallidos: {resultado.servidores_fallidos}\n"
        )
        lineas = []
        for elemento in resultado.resultados:
            nombre = elemento.nombre_servidor or f"id {elemento.id_servidor}"
            if elemento.estado == "error":
                lineas.append(f"❌ {nombre}: {elemento.mensaje_error}")
                continue
            detalle = "completada"
            if resultado.accion.value == "obtener_diagnostico" and elemento.datos:
                detalle = (
                    f"CPU {self._formatear_porcentaje(elemento.datos.get('cpu_porcentaje'))}, "
                    f"RAM {self._formatear_porcentaje(elemento.datos.get('memoria_porcentaje'))}, "
                    f"disco {self._formatear_porcentaje(elemento.datos.get('disco_porcentaje'))}"
                )
            elif resultado.accion in ACCIONES_OPERACION and elemento.datos:
                detalle = resumir_operacion(resultado.accion.value, elemento.datos)
            elif resultado.accion.value.endswith("servicio") and elemento.datos:
                detalle = f"servicio {elemento.datos.get('estado', 'no disponible')}"
            elif resultado.accion.value == "listar_usuarios_sistema" and elemento.datos:
                detalle = f"{elemento.datos.get('total_usuarios', 0)} usuario(s)"
            elif resultado.accion.value.endswith("usuario_sistema") and elemento.datos:
                detalle = (
                    f"cuenta {elemento.datos.get('nombre_usuario', 'no disponible')}: "
                    f"{elemento.datos.get('estado', 'desconocido')}"
                )
            lineas.append(f"✅ {nombre}: {detalle}")

        mensajes: list[str] = []
        actual = encabezado
        for linea in lineas:
            candidato = f"{actual}\n{linea}"
            if len(candidato) > LIMITE_MENSAJE_TELEGRAM and actual != encabezado:
                mensajes.append(actual)
                actual = f"Continuación:\n{linea}"
            else:
                actual = candidato
        mensajes.append(actual)
        return mensajes

    @staticmethod
    def _formatear_porcentaje(valor: object) -> str:
        if not isinstance(valor, (int, float)) or isinstance(valor, bool):
            return "No disponible"
        return f"{valor:.2f} %"

    @staticmethod
    def _formatear_tiempo_actividad(valor: object) -> str:
        if not isinstance(valor, int) or isinstance(valor, bool) or valor < 0:
            return "No disponible"
        dias, resto = divmod(valor, 86_400)
        horas, resto = divmod(resto, 3_600)
        minutos = resto // 60
        return f"{dias} d, {horas} h, {minutos} min"

    @staticmethod
    def _formatear_texto_diagnostico(valor: object) -> str:
        return valor if isinstance(valor, str) and valor else "No disponible"

    def _formatear_resultado(self, resultado: ResultadoAccionRespuesta) -> str:
        if resultado.accion.value == "obtener_diagnostico":
            datos = resultado.datos
            return (
                f"Servidor: {resultado.nombre_servidor}\n"
                f"Sistema: {self._formatear_texto_diagnostico(datos.get('sistema'))}\n"
                f"Versión: {self._formatear_texto_diagnostico(datos.get('version'))}\n"
                f"Equipo: {self._formatear_texto_diagnostico(datos.get('nombre_equipo'))}\n"
                "Estado: Disponible\n"
                f"CPU: {self._formatear_porcentaje(datos.get('cpu_porcentaje'))}\n"
                f"RAM: {self._formatear_porcentaje(datos.get('memoria_porcentaje'))}\n"
                f"Disco: {self._formatear_porcentaje(datos.get('disco_porcentaje'))}\n"
                "Tiempo de actividad: "
                f"{self._formatear_tiempo_actividad(datos.get('tiempo_actividad_segundos'))}"
            )
        if resultado.accion.value in {
            "consultar_servicio",
            "iniciar_servicio",
            "detener_servicio",
            "reiniciar_servicio",
        }:
            datos = resultado.datos
            inicio_automatico = datos.get("inicio_automatico")
            if inicio_automatico is True:
                texto_inicio = "Sí"
            elif inicio_automatico is False:
                texto_inicio = "No"
            else:
                texto_inicio = "No disponible"
            operacion = self._formatear_texto_diagnostico(
                datos.get("accion_realizada")
            ).capitalize()
            estado = self._formatear_texto_diagnostico(datos.get("estado")).capitalize()
            return (
                f"Servidor: {resultado.nombre_servidor}\n"
                f"Sistema: {self._formatear_sistema(resultado.sistema_operativo)}\n"
                f"Operación: {operacion}\n"
                f"Servicio: {datos.get('nombre_servicio')}\n"
                f"Estado del servicio: {estado}\n"
                f"Estado nativo: {datos.get('estado_nativo')}\n"
                f"Inicio automático: {texto_inicio}"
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
        encabezado = (
            f"Servidor: {resultado.nombre_servidor}\n"
            f"Sistema: {self._formatear_sistema(resultado.sistema_operativo)}\n"
            "Estado: Completada\n"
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
        return encabezado + "Reinicio programado en 60 segundos."

    async def operacion_monitoreo(self, actualizacion: Update, contexto: CallbackContext) -> None:
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        comando = actualizacion.effective_message.text.split()[0].split("@")[0].lstrip("/")
        try:
            if comando == "monitoreo" and contexto.args:
                datos = interpretar_umbrales(contexto.args)
                seleccion = self._obtener_seleccion(contexto)
                if (
                    seleccion is None
                    or seleccion.ids_servidores is None
                    or len(seleccion.ids_servidores) != 1
                ):
                    await self._responder(
                        actualizacion, "Selecciona un solo servidor para configurar sus umbrales."
                    )
                    return
                await self._gestor.configurar_monitoreo(
                    acceso[0], acceso[1], seleccion.ids_servidores[0], datos
                )
                await self._responder(
                    actualizacion,
                    "Política de monitoreo guardada. Las notificaciones requieren el proceso de monitoreo y un destino suscrito activos.",
                )
                return
            if comando == "alertas" and (
                len(contexto.args) > 1
                or (contexto.args and contexto.args[0] not in {"activa", "recuperada", "todas"})
            ):
                raise ValueError("filtro no válido")
            filtro = contexto.args[0] if contexto.args else "activa"
            registros = await self._gestor.consultar_monitoreo(
                acceso[0],
                acceso[1],
                configuraciones=comando == "monitoreo",
                estado=None if filtro == "todas" else EstadoAlerta(filtro),
            )
            for parte in dividir_texto(
                formatear_monitoreo(registros, comando == "monitoreo"), LIMITE_MENSAJE_TELEGRAM
            ):
                await self._responder(actualizacion, parte)
        except (ValueError, ValidationError):
            await self._responder(
                actualizacion,
                "Uso: /alertas [activa|recuperada|todas] o /monitoreo [cpu ram disco [servicios...]]. Umbrales: 0 a 100.",
            )
        except ErrorHermes as error:
            await self._responder(actualizacion, error.mensaje)

    async def operacion_ampliada(self, actualizacion: Update, contexto: CallbackContext) -> None:
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        comando = actualizacion.effective_message.text.split()[0].split("@")[0].lstrip("/")
        try:
            codigo, solicitud, sensible = interpretar_operacion_chat(comando, contexto.args)
        except (ValueError, ErrorHermes):
            await self._responder(
                actualizacion, f"Uso correcto: /{comando} {COMANDOS_OPERACION[comando][1]}"
            )
            return
        if sensible:
            await self._solicitar_accion_sensible(
                actualizacion,
                contexto,
                codigo,
                solicitud,
                f"detener el proceso {solicitud.parametros['id_proceso']} (forzado: {solicitud.parametros['forzar']})",
                acceso=acceso,
            )
        else:
            await self._ejecutar_accion(actualizacion, contexto, codigo, solicitud, acceso=acceso)

    async def obtener_diagnostico(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita al backend el diagnóstico normalizado del servidor elegido."""

        await self._ejecutar_accion(
            actualizacion,
            contexto,
            "obtener_diagnostico",
            SolicitudEjecucionAccion(),
        )

    async def obtener_identidad(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Solicita la acción de identidad al backend común."""

        await self._ejecutar_accion(
            actualizacion,
            contexto,
            "obtener_identidad",
            SolicitudEjecucionAccion(),
        )

    async def _elegir_servidor_para_menu(
        self, actualizacion: Update, contexto: CallbackContext, elegir: AccionMenu
    ) -> None:
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return
        seleccion = self._obtener_seleccion(contexto)
        if (
            seleccion is not None
            and seleccion.ids_servidores
            and len(seleccion.ids_servidores) == 1
        ):
            await elegir(actualizacion, contexto, acceso, seleccion.ids_servidores[0])
            return
        try:
            servidores = await self._gestor.consultar_servidores(acceso[0], acceso[1])
        except ErrorHermes as error:
            await self._responder(
                actualizacion, f"No fue posible consultar servidores: {error.mensaje}"
            )
            return
        await self._abrir_menu(
            actualizacion,
            contexto,
            "Elige la VPS para esta operación.",
            [(servidor.nombre, servidor.id_servidor) for servidor in servidores],
            elegir,
        )

    async def _menu_accion_remota(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        catalogo: Literal["procesos", "servicios"],
        codigo_accion: str,
        *,
        verbo: str | None = None,
    ) -> None:
        async def listar(
            actualizacion: Update,
            contexto: CallbackContext,
            acceso: AccesoTelegram,
            servidor: ValorMenu,
        ) -> None:
            id_servidor = int(servidor)
            try:
                lineas = await self._gestor.listar_opciones_remotas(
                    acceso[0], acceso[1], id_servidor, catalogo
                )
            except ErrorHermes as error:
                await self._responder(
                    actualizacion, f"No fue posible consultar {catalogo}: {error.mensaje}"
                )
                return

            async def aplicar(
                actualizacion: Update,
                contexto: CallbackContext,
                acceso: AccesoTelegram,
                valor: ValorMenu,
            ) -> None:
                seleccion = SeleccionServidores(ids_servidores=[id_servidor])
                parametro = "id_proceso" if catalogo == "procesos" else "nombre_servicio"
                datos = SolicitudEjecucionAccion(parametros={parametro: valor})
                if verbo is None:
                    await self._ejecutar_accion(
                        actualizacion,
                        contexto,
                        codigo_accion,
                        datos,
                        seleccion=seleccion,
                        acceso=acceso,
                    )
                else:
                    await self._solicitar_accion_sensible(
                        actualizacion,
                        contexto,
                        codigo_accion,
                        datos,
                        f"{verbo} el servicio {valor}",
                        seleccion=seleccion,
                        acceso=acceso,
                    )

            opciones: list[tuple[str, ValorMenu]] = []
            for linea in lineas:
                if catalogo == "procesos":
                    partes = linea.split(maxsplit=1)
                    if len(partes) == 2:
                        pid = self._convertir_entero_acotado(partes[0], MAX_ID_PROCESO)
                        if pid is not None:
                            opciones.append((f"{partes[1][:50]} · PID {pid}", pid))
                else:
                    try:
                        servicio = ParametrosServicio(nombre_servicio=linea)
                    except ValidationError:
                        continue
                    opciones.append((servicio.nombre_servicio, servicio.nombre_servicio))
            await self._abrir_menu(
                actualizacion, contexto, f"Elige en la lista de {catalogo}.", opciones, aplicar
            )

        await self._elegir_servidor_para_menu(actualizacion, contexto, listar)

    async def consultar_proceso(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Valida sintaxis básica y deja el rango al esquema central de la acción."""

        if not contexto.args:
            await self._menu_accion_remota(actualizacion, contexto, "procesos", "consultar_proceso")
            return
        id_proceso = (
            self._convertir_entero_acotado(contexto.args[0], MAX_ID_PROCESO)
            if len(contexto.args) == 1
            else None
        )
        if id_proceso is None:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(actualizacion, "Uso correcto: /proceso <id>.")
            return
        await self._ejecutar_accion(
            actualizacion,
            contexto,
            "consultar_proceso",
            SolicitudEjecucionAccion(parametros={"id_proceso": id_proceso}),
        )

    async def consultar_servicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Consulta un nombre exacto mediante el catálogo común."""

        if not contexto.args:
            await self._menu_accion_remota(
                actualizacion, contexto, "servicios", "consultar_servicio"
            )
            return
        if len(contexto.args) != 1:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(actualizacion, "Uso correcto: /servicio <nombre>.")
            return
        await self._ejecutar_accion(
            actualizacion,
            contexto,
            "consultar_servicio",
            SolicitudEjecucionAccion(
                parametros={"nombre_servicio": contexto.args[0]},
            ),
        )

    async def mostrar_usuarios_sistema(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Lista cuentas locales mediante el backend común."""

        if contexto.args:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(actualizacion, "Uso correcto: /usuarios.")
            return
        await self._ejecutar_accion(
            actualizacion,
            contexto,
            "listar_usuarios_sistema",
            SolicitudEjecucionAccion(),
        )

    async def _menu_cuentas(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        codigo_accion: str,
        verbo: str,
        *,
        operacion_grupo: Literal["agregar", "quitar"] | None = None,
    ) -> None:
        async def listar(
            actualizacion: Update,
            contexto: CallbackContext,
            acceso: AccesoTelegram,
            servidor: ValorMenu,
        ) -> None:
            id_servidor = int(servidor)
            try:
                resultado = await self._gestor.ejecutar_accion(
                    acceso[0],
                    acceso[1],
                    id_servidor,
                    "listar_usuarios_sistema",
                    SolicitudEjecucionAccion(),
                )
            except ErrorHermes as error:
                await self._responder(
                    actualizacion, f"No fue posible listar cuentas: {error.mensaje}"
                )
                return

            cuentas = {}
            opciones: list[tuple[str, ValorMenu]] = []
            for cuenta in resultado.datos.get("usuarios", []):
                if cuenta.get("cuenta_protegida"):
                    continue
                try:
                    nombre = ParametrosNombreUsuarioSistema(
                        nombre_usuario=cuenta["nombre_usuario"]
                    ).nombre_usuario
                except (KeyError, ValidationError):
                    continue
                cuentas[nombre] = tuple(cuenta.get("grupos", []))
                opciones.append((f"{nombre} · {cuenta.get('estado', 'desconocido')}", nombre))

            async def elegir(
                actualizacion: Update,
                contexto: CallbackContext,
                acceso: AccesoTelegram,
                cuenta: ValorMenu,
            ) -> None:
                nombre = str(cuenta)
                if operacion_grupo is not None:
                    await self._menu_grupos_de_cuenta(
                        actualizacion,
                        contexto,
                        acceso,
                        id_servidor,
                        nombre,
                        cuentas[nombre],
                        operacion_grupo,
                    )
                    return
                await self._solicitar_accion_sensible(
                    actualizacion,
                    contexto,
                    codigo_accion,
                    SolicitudEjecucionAccion(parametros={"nombre_usuario": nombre}),
                    f"{verbo} la cuenta {nombre}",
                    acceso=acceso,
                    seleccion=SeleccionServidores(ids_servidores=[id_servidor]),
                )

            await self._abrir_menu(
                actualizacion, contexto, "Elige una cuenta local.", opciones, elegir
            )

        await self._elegir_servidor_para_menu(actualizacion, contexto, listar)

    async def _menu_grupos_de_cuenta(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: AccesoTelegram,
        id_servidor: int,
        nombre_usuario: str,
        grupos_actuales: tuple[str, ...],
        operacion: Literal["agregar", "quitar"],
    ) -> None:
        grupos = grupos_actuales
        if operacion == "agregar":
            try:
                disponibles = await self._gestor.listar_opciones_remotas(
                    acceso[0], acceso[1], id_servidor, "grupos"
                )
            except ErrorHermes as error:
                await self._responder(
                    actualizacion, f"No fue posible listar grupos: {error.mensaje}"
                )
                return
            grupos = tuple(grupo for grupo in disponibles if grupo not in grupos_actuales)

        opciones: list[tuple[str, ValorMenu]] = []
        for grupo in grupos:
            try:
                datos = ParametrosCambioGrupoUsuarioSistema(
                    nombre_usuario=nombre_usuario,
                    nombre_grupo=grupo,
                    operacion_grupo=operacion,
                )
            except ValidationError:
                continue
            opciones.append((datos.nombre_grupo, datos.nombre_grupo))

        async def elegir(
            actualizacion: Update,
            contexto: CallbackContext,
            acceso: AccesoTelegram,
            grupo: ValorMenu,
        ) -> None:
            await self._solicitar_accion_sensible(
                actualizacion,
                contexto,
                "cambiar_grupo_usuario_sistema",
                SolicitudEjecucionAccion(
                    parametros={
                        "nombre_usuario": nombre_usuario,
                        "nombre_grupo": grupo,
                        "operacion_grupo": operacion,
                        "autorizar_cuenta_protegida": False,
                    }
                ),
                f"{operacion} la cuenta {nombre_usuario} en el grupo {grupo}",
                acceso=acceso,
                seleccion=SeleccionServidores(ids_servidores=[id_servidor]),
            )

        await self._abrir_menu(
            actualizacion,
            contexto,
            f"Elige el grupo local para {nombre_usuario}.",
            opciones,
            elegir,
        )

    async def crear_usuario_sistema(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Crea una cuenta sin contraseña y deshabilitada tras confirmar."""

        if not contexto.args:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(
                    actualizacion,
                    "Uso correcto: /crear_usuario <cuenta> [nombre para mostrar].",
                )
            return
        nombre_usuario = contexto.args[0]
        nombre_mostrar = " ".join(contexto.args[1:]) or None
        await self._solicitar_accion_sensible(
            actualizacion,
            contexto,
            "crear_usuario_sistema",
            SolicitudEjecucionAccion(
                parametros={
                    "nombre_usuario": nombre_usuario,
                    "nombre_mostrar": nombre_mostrar,
                }
            ),
            f"crear la cuenta local {nombre_usuario}, inicialmente deshabilitada",
        )

    async def _cambiar_grupo_usuario(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        operacion: Literal["agregar", "quitar"],
        comando: str,
    ) -> None:
        if not contexto.args:
            await self._menu_cuentas(
                actualizacion,
                contexto,
                "cambiar_grupo_usuario_sistema",
                operacion,
                operacion_grupo=operacion,
            )
            return
        if len(contexto.args) < 2:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(
                    actualizacion,
                    f"Uso correcto: /{comando} <cuenta> <grupo>.",
                )
            return
        nombre_usuario = contexto.args[0]
        nombre_grupo = " ".join(contexto.args[1:])
        await self._solicitar_accion_sensible(
            actualizacion,
            contexto,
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
        )

    async def agregar_usuario_grupo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita agregar una cuenta a un grupo no protegido."""

        await self._cambiar_grupo_usuario(actualizacion, contexto, "agregar", "agregar_grupo")

    async def quitar_usuario_grupo(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita quitar una cuenta de un grupo no protegido."""

        await self._cambiar_grupo_usuario(actualizacion, contexto, "quitar", "quitar_grupo")

    async def _cambiar_estado_usuario(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        codigo_accion: str,
        verbo: str,
        comando: str,
    ) -> None:
        if not contexto.args:
            await self._menu_cuentas(actualizacion, contexto, codigo_accion, verbo)
            return
        if len(contexto.args) != 1:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(
                    actualizacion,
                    f"Uso correcto: /{comando} <cuenta>.",
                )
            return
        nombre_usuario = contexto.args[0]
        await self._solicitar_accion_sensible(
            actualizacion,
            contexto,
            codigo_accion,
            SolicitudEjecucionAccion(
                parametros={
                    "nombre_usuario": nombre_usuario,
                    "autorizar_cuenta_protegida": False,
                }
            ),
            f"{verbo} la cuenta local {nombre_usuario}",
        )

    async def bloquear_usuario_sistema(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        await self._cambiar_estado_usuario(
            actualizacion,
            contexto,
            "bloquear_usuario_sistema",
            "bloquear",
            "bloquear_usuario",
        )

    async def desbloquear_usuario_sistema(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        await self._cambiar_estado_usuario(
            actualizacion,
            contexto,
            "desbloquear_usuario_sistema",
            "habilitar",
            "desbloquear_usuario",
        )

    async def eliminar_usuario_sistema(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        await self._cambiar_estado_usuario(
            actualizacion,
            contexto,
            "eliminar_usuario_sistema",
            "eliminar junto con su directorio de usuario",
            "eliminar_usuario",
        )

    async def _solicitar_accion_sensible(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        codigo_accion: str,
        solicitud: SolicitudEjecucionAccion,
        descripcion: str,
        *,
        seleccion: SeleccionServidores | None = None,
        acceso: AccesoTelegram | None = None,
    ) -> None:
        """Crea una confirmación de un uso tras validar permiso y parámetros."""

        acceso = acceso or await self._autorizar(actualizacion)
        if acceso is None:
            return
        seleccion = seleccion or self._obtener_seleccion(contexto)
        if seleccion is None:
            await self._responder(actualizacion, "Selecciona primero uno o más servidores.")
            return
        try:
            ids = seleccion.ids_servidores
            if ids is not None and len(ids) == 1:
                servidor = await self._gestor.comprobar_accion_sensible(
                    acceso[0],
                    acceso[1],
                    ids[0],
                    codigo_accion,
                    solicitud,
                )
                seleccion_fijada = SeleccionServidores(ids_servidores=[servidor.id_servidor])
                descripcion_destino = servidor.nombre
            else:
                seleccion_fijada, cantidad = await self._gestor.comprobar_accion_sensible_multiple(
                    acceso[0],
                    acceso[1],
                    codigo_accion,
                    SolicitudEjecucionMultiple(
                        seleccion=seleccion,
                        parametros=solicitud.parametros,
                    ),
                )
                descripcion_destino = f"{cantidad} servidores"
        except ErrorHermes as error:
            await self._responder(
                actualizacion,
                f"No se puede solicitar la operación: {error.mensaje}",
            )
            return
        codigo_aleatorio = secrets.token_urlsafe(9)
        contexto.user_data[CLAVE_CONFIRMACION_ACCION] = ConfirmacionAccionSensible(
            seleccion=seleccion_fijada,
            codigo_accion=codigo_accion,
            solicitud=solicitud,
            codigo_aleatorio=codigo_aleatorio,
            vence_en=monotonic() + self._configuracion.tiempo_confirmacion_telegram_segundos,
        )
        teclado = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "Confirmar",
                        callback_data=f"accion:confirmar:{codigo_aleatorio}",
                    ),
                    InlineKeyboardButton(
                        "Cancelar",
                        callback_data=f"accion:cancelar:{codigo_aleatorio}",
                    ),
                ]
            ]
        )
        await self._responder(
            actualizacion,
            f"¿Confirmas {descripcion} en {descripcion_destino}? "
            "La confirmación caduca pronto y sus destinos ya quedaron fijados.",
            teclado,
        )

    async def _solicitar_operacion_servicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        codigo_accion: str,
        verbo: str,
        comando: str,
    ) -> None:
        if not contexto.args:
            await self._menu_accion_remota(
                actualizacion, contexto, "servicios", codigo_accion, verbo=verbo
            )
            return
        if len(contexto.args) != 1:
            if await self._autorizar(actualizacion) is not None:
                await self._responder(
                    actualizacion,
                    f"Uso correcto: /{comando} <nombre>.",
                )
            return
        nombre_servicio = contexto.args[0]
        await self._solicitar_accion_sensible(
            actualizacion,
            contexto,
            codigo_accion,
            SolicitudEjecucionAccion(
                parametros={"nombre_servicio": nombre_servicio},
            ),
            f"{verbo} el servicio {nombre_servicio}",
        )

    async def iniciar_servicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita confirmación antes de iniciar un servicio."""

        await self._solicitar_operacion_servicio(
            actualizacion,
            contexto,
            "iniciar_servicio",
            "iniciar",
            "iniciar_servicio",
        )

    async def detener_servicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita confirmación antes de detener un servicio."""

        await self._solicitar_operacion_servicio(
            actualizacion,
            contexto,
            "detener_servicio",
            "detener",
            "detener_servicio",
        )

    async def reiniciar_servicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita confirmación antes de reiniciar un servicio."""

        await self._solicitar_operacion_servicio(
            actualizacion,
            contexto,
            "reiniciar_servicio",
            "reiniciar",
            "reiniciar_servicio",
        )

    async def solicitar_reinicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Solicita confirmación para el reinicio completo del servidor."""

        await self._solicitar_accion_sensible(
            actualizacion,
            contexto,
            "reiniciar_servidor",
            SolicitudEjecucionAccion(),
            "reiniciar el servidor",
        )

    async def resolver_accion_sensible(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Valida usuario, desafío y caducidad antes de ejecutar la acción ligada."""

        consulta = actualizacion.callback_query
        if consulta is None or not isinstance(consulta.data, str):
            return
        await consulta.answer()
        if await self._autorizar(actualizacion) is None:
            return
        _, decision, codigo = consulta.data.split(":", maxsplit=2)
        pendiente = contexto.user_data.pop(CLAVE_CONFIRMACION_ACCION, None)
        if (
            not isinstance(pendiente, ConfirmacionAccionSensible)
            or monotonic() > pendiente.vence_en
            or not compare_digest(codigo, pendiente.codigo_aleatorio)
        ):
            await self._responder(actualizacion, "La confirmación no es válida o ha caducado.")
            return
        if decision == "cancelar":
            await self._responder(actualizacion, "Operación cancelada.")
            return
        self._guardar_seleccion(contexto, pendiente.seleccion)
        await self._ejecutar_accion(
            actualizacion,
            contexto,
            pendiente.codigo_accion,
            pendiente.solicitud.model_copy(update={"confirmar": True}),
        )

    async def resolver_reinicio(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
    ) -> None:
        """Alias interno conservado para la integración previa de reinicio."""

        await self.resolver_accion_sensible(actualizacion, contexto)

    async def cancelar(self, actualizacion: Update, contexto: CallbackContext) -> None:
        """Descarta cualquier desafío sensible del usuario."""

        if await self._autorizar(actualizacion) is None:
            return
        pendiente_accion = contexto.user_data.pop(CLAVE_CONFIRMACION_ACCION, None)
        pendiente_despliegue = contexto.user_data.pop(CLAVE_CONFIRMACION_DESPLIEGUE, None)
        pendiente_alta = contexto.user_data.pop(CLAVE_ALTA_SERVIDOR, None)
        menu = contexto.user_data.pop(CLAVE_MENU, None)
        datos_despliegue = contexto.user_data.pop(CLAVE_DATOS_DESPLIEGUE, None)
        texto = (
            "Confirmación cancelada."
            if any(
                pendiente is not None
                for pendiente in (
                    pendiente_accion,
                    pendiente_despliegue,
                    pendiente_alta,
                    menu,
                    datos_despliegue,
                )
            )
            else "No hay confirmaciones pendientes."
        )
        await self._responder(actualizacion, texto)

    async def comando_desconocido(
        self,
        actualizacion: Update,
        _: CallbackContext,
    ) -> None:
        """Rechaza órdenes no registradas sin intentar interpretarlas."""

        if await self._autorizar(actualizacion) is not None:
            await self._responder(actualizacion, "Comando no reconocido. Usa /ayuda.")

    async def manejar_error(self, _: object, contexto: CallbackContext) -> None:
        """Registra solo el tipo del fallo para evitar filtrar mensajes o el token."""

        registrador.error(
            "La interfaz Telegram encontró un error controlado por su límite. tipo=%s",
            type(contexto.error).__name__,
        )


def crear_aplicacion_telegram(
    configuracion: Configuracion,
    gestor: GestorTelegram,
    motor_base_datos: AsyncEngine,
) -> Application:
    """Construye el cliente de sondeo con plazos y concurrencia explícitos."""

    if not configuracion.telegram_habilitado or configuracion.token_telegram is None:
        raise RuntimeError("La interfaz Telegram no está habilitada en la configuración.")
    token = configuracion.token_telegram.get_secret_value()
    interfaz = InterfazTelegram(gestor, configuracion, motor_base_datos)
    aplicacion = (
        ApplicationBuilder()
        .token(token)
        .concurrent_updates(False)
        .connect_timeout(10)
        .read_timeout(15)
        .write_timeout(15)
        .pool_timeout(5)
        .get_updates_connect_timeout(10)
        .get_updates_read_timeout(30)
        .get_updates_write_timeout(15)
        .get_updates_pool_timeout(5)
        .post_init(interfaz.preparar)
        .post_shutdown(interfaz.cerrar)
        .build()
    )
    interfaz.registrar(aplicacion)
    aplicacion.bot_data["interfaz_telegram"] = interfaz
    return aplicacion
