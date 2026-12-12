"""Selección de modelo y tareas locales de IA para el propietario de Telegram."""

import asyncio
import logging
import secrets
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.ext import (
    Application,
    CallbackContext,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorHermes
from aplicacion.esquemas.acciones import SeleccionServidores
from aplicacion.servicios.gestor_telegram import GestorTelegram
from aplicacion.servicios.ia_local import PROVEEDORES_IA, IALocal
from aplicacion.servicios.instrucciones_ia import (
    construir_instrucciones_sistema,
    preparar_espacio_agente,
)
from aplicacion.servicios.sesion_ia import SesionHerramientasIA
from aplicacion.servicios.tipos_ia import ErrorIALocal, ModeloIA

registrador = logging.getLogger(__name__)
CLAVE_IA = "configuracion_ia"
CLAVE_MENU_IA = "menu_ia"


@dataclass
class MenuIA:
    nonce: str
    creado: float
    proveedores: tuple[str, ...] = ()
    modelos: tuple[ModeloIA, ...] = ()
    modelo: ModeloIA | None = None


class InterfazIATelegram:
    def __init__(
        self,
        gestor: GestorTelegram,
        configuracion: Configuracion,
        autorizar: Callable[[Update], Awaitable[tuple[int, int, str] | None]],
    ) -> None:
        self._gestor = gestor
        self._configuracion = configuracion
        self._autorizar = autorizar
        self._ia = IALocal(configuracion)
        self._tarea: asyncio.Task | None = None

    def registrar(self, aplicacion: Application) -> None:
        aplicacion.add_handler(CommandHandler("ia", self.comando))
        aplicacion.add_handler(CallbackQueryHandler(self.elegir, pattern=r"^ia:"))
        aplicacion.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.texto))

    async def cerrar(self) -> None:
        if self._tarea is not None and not self._tarea.done():
            self._tarea.cancel()
            with suppress(asyncio.CancelledError):
                await self._tarea

    async def _acceso(self, actualizacion: Update) -> tuple[int, int, str] | None:
        acceso = await self._autorizar(actualizacion)
        if acceso is None:
            return None
        if not self._configuracion.ia_habilitada:
            await actualizacion.effective_message.reply_text(
                "IA está deshabilitada. Habilita HERMES_IA_HABILITADA en la configuración local."
            )
            return None
        try:
            await self._gestor.registrar_ia(acceso[0], acceso[1], "autorizacion")
        except ErrorHermes as error:
            await actualizacion.effective_message.reply_text(error.mensaje)
            return None
        return acceso

    async def comando(self, actualizacion: Update, contexto: CallbackContext) -> None:
        acceso = await self._acceso(actualizacion)
        if acceso is None:
            return
        mensaje = actualizacion.effective_message
        argumentos = contexto.args
        if argumentos == ["detener"]:
            if self._tarea is None or self._tarea.done():
                await mensaje.reply_text("No hay una tarea de IA en ejecución.")
            else:
                self._tarea.cancel()
                with suppress(asyncio.CancelledError):
                    await self._tarea
                await mensaje.reply_text(
                    "Tarea de IA detenida. Los cambios ya realizados se conservan."
                )
            return
        if argumentos == ["salir"]:
            contexto.user_data.pop(CLAVE_IA, None)
            contexto.user_data.pop(CLAVE_MENU_IA, None)
            await mensaje.reply_text(
                "Modo IA desactivado. Para detener una tarea activa utiliza /ia detener."
            )
            return
        if argumentos == ["estado"]:
            seleccion = contexto.user_data.get(CLAVE_IA)
            estado = (
                "en ejecución"
                if self._tarea is not None and not self._tarea.done()
                else "sin tarea activa"
            )
            detalle = self._detalle(*seleccion) if seleccion else "modelo sin seleccionar"
            await mensaje.reply_text(
                f"IA: {detalle}; {estado}.\nHerramientas: inventario y SSH de Hermes con autorización del propietario.\nEspacio del agente: temporal e independiente por tarea."
            )
            return
        if not argumentos or argumentos == ["modelos"]:
            nonce = secrets.token_hex(4)
            proveedores = tuple(PROVEEDORES_IA)
            contexto.user_data[CLAVE_MENU_IA] = MenuIA(nonce, monotonic(), proveedores)
            teclado = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(
                            PROVEEDORES_IA[proveedor], callback_data=f"ia:{nonce}:cli:{indice}"
                        )
                    ]
                    for indice, proveedor in enumerate(proveedores)
                ]
            )
            await mensaje.reply_text(
                "Elige el CLI de IA y después uno de sus modelos disponibles.\n"
                "Hermes usa SSH y las cuentas guardadas de cada servidor. El agente trabaja en un espacio local temporal.\n"
                "La IA puede administrar los servidores guardados por SSH. La selección del chat orienta el destino; también puedes nombrar otro VPS. Cada mensaje inicia una tarea independiente.",
                reply_markup=teclado,
            )
            return
        texto = getattr(mensaje, "text", None)
        partes_texto = texto.split(maxsplit=1) if isinstance(texto, str) else []
        instruccion = (
            partes_texto[1]
            if len(partes_texto) == 2 and partes_texto[0].split("@")[0] == "/ia"
            else " ".join(argumentos)
        )
        await self._iniciar(actualizacion, contexto, acceso, instruccion)

    async def elegir(self, actualizacion: Update, contexto: CallbackContext) -> None:
        consulta = actualizacion.callback_query
        if consulta is None:
            return
        await consulta.answer()
        if await self._acceso(actualizacion) is None:
            return
        mensaje = actualizacion.effective_message
        menu = contexto.user_data.get(CLAVE_MENU_IA)
        partes = (consulta.data or "").split(":")
        if (
            not menu
            or len(partes) != 4
            or partes[1] != menu.nonce
            or monotonic() - menu.creado > 300
            or not partes[3].isdigit()
            or len(partes[3]) > 2
        ):
            await mensaje.reply_text(
                "Este menú de IA caducó o no es válido. Envía /ia para abrir otro."
            )
            return
        indice = int(partes[3])
        if partes[2] == "cli" and indice < len(menu.proveedores):
            proveedor = menu.proveedores[indice]
            try:
                modelos = await self._ia.listar_modelos(proveedor)
            except ErrorIALocal as error:
                await mensaje.reply_text(str(error))
                return
            # Una consulta lenta no debe reemplazar un menú que ya se cambió o cerró.
            if contexto.user_data.get(CLAVE_MENU_IA) is not menu:
                return
            nonce = secrets.token_hex(4)
            contexto.user_data[CLAVE_MENU_IA] = MenuIA(nonce, monotonic(), modelos=tuple(modelos))
            await mensaje.reply_text(
                f"{PROVEEDORES_IA[proveedor]}: elige el modelo disponible en tu sesión local.",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [InlineKeyboardButton(m.nombre, callback_data=f"ia:{nonce}:modelo:{i}")]
                        for i, m in enumerate(modelos)
                    ]
                ),
            )
        elif partes[2] == "modelo" and indice < len(menu.modelos):
            modelo = menu.modelos[indice]
            if not modelo.esfuerzos:
                await self._seleccionar(contexto, mensaje, modelo, "")
                return
            # Invalida también botones anteriores de esfuerzo al cambiar modelo.
            nonce = secrets.token_hex(4)
            contexto.user_data[CLAVE_MENU_IA] = MenuIA(nonce, monotonic(), modelo=modelo)
            await mensaje.reply_text(
                f"Modelo: {modelo.nombre}. Elige el esfuerzo:",
                reply_markup=InlineKeyboardMarkup(
                    [
                        [
                            InlineKeyboardButton(
                                esfuerzo, callback_data=f"ia:{nonce}:esfuerzo:{posicion}"
                            )
                        ]
                        for posicion, esfuerzo in enumerate(modelo.esfuerzos)
                    ]
                ),
            )
        elif partes[2] == "esfuerzo" and menu.modelo and indice < len(menu.modelo.esfuerzos):
            modelo = menu.modelo
            esfuerzo = modelo.esfuerzos[indice]
            await self._seleccionar(contexto, mensaje, modelo, esfuerzo)
        else:
            await mensaje.reply_text("Opción de IA no válida. Envía /ia para abrir otro menú.")

    @staticmethod
    def _detalle(modelo: ModeloIA, esfuerzo: str) -> str:
        detalle = f"{PROVEEDORES_IA[modelo.proveedor]} · {modelo.identificador}"
        return f"{detalle} · {esfuerzo}" if esfuerzo else detalle

    async def _seleccionar(
        self, contexto: CallbackContext, mensaje: Message, modelo: ModeloIA, esfuerzo: str
    ) -> None:
        contexto.user_data[CLAVE_IA] = (modelo, esfuerzo)
        contexto.user_data.pop(CLAVE_MENU_IA, None)
        await mensaje.reply_text(
            f"IA lista: {self._detalle(modelo, esfuerzo)}.\nEnvía /ia <instrucción> o un mensaje de texto. /ia detener interrumpe la tarea; /ia salir desactiva los mensajes a IA."
        )

    async def texto(self, actualizacion: Update, contexto: CallbackContext) -> None:
        if CLAVE_IA not in contexto.user_data:
            return
        acceso = await self._acceso(actualizacion)
        if acceso is not None:
            await self._iniciar(
                actualizacion, contexto, acceso, actualizacion.effective_message.text or ""
            )

    async def _iniciar(
        self,
        actualizacion: Update,
        contexto: CallbackContext,
        acceso: tuple[int, int, str],
        instruccion: str,
    ) -> None:
        seleccion = contexto.user_data.get(CLAVE_IA)
        mensaje = actualizacion.effective_message
        if seleccion is None:
            await mensaje.reply_text("Primero envía /ia y elige CLI y modelo.")
            return
        if self._tarea is not None and not self._tarea.done():
            await mensaje.reply_text(
                "Ya hay una tarea de IA en curso. Consulta /ia estado o usa /ia detener."
            )
            return
        modelo, esfuerzo = seleccion
        await self._gestor.registrar_ia(
            acceso[0],
            acceso[1],
            "iniciada",
            modelo.identificador,
            esfuerzo,
            proveedor=modelo.proveedor,
        )
        await mensaje.reply_text(
            f"IA está trabajando con Hermes y los servidores guardados: {self._detalle(modelo, esfuerzo)}. Puedes usar /ia detener."
        )
        self._tarea = asyncio.create_task(
            self._ejecutar(
                actualizacion,
                acceso,
                modelo,
                esfuerzo,
                instruccion,
                seleccion=self._seleccion_chat(contexto),
            )
        )

    @staticmethod
    def _seleccion_chat(contexto: CallbackContext) -> SeleccionServidores | None:
        seleccion = contexto.user_data.get("seleccion_servidores")
        if isinstance(seleccion, SeleccionServidores):
            return seleccion.model_copy(deep=True)
        identificador = contexto.user_data.get("id_servidor_seleccionado")
        return (
            SeleccionServidores(ids_servidores=[identificador])
            if type(identificador) is int and identificador > 0
            else None
        )

    async def _ejecutar(
        self,
        actualizacion: Update,
        acceso: tuple[int, int, str],
        modelo: ModeloIA,
        esfuerzo: str,
        instruccion: str,
        *,
        seleccion: SeleccionServidores | None = None,
    ) -> None:
        estado = "completada"
        try:
            try:
                async with SesionHerramientasIA(
                    self._gestor, self._configuracion, acceso, seleccion
                ) as herramientas:
                    with TemporaryDirectory(prefix="hermes-agente-") as temporal:
                        directorio = Path(temporal)
                        instrucciones = construir_instrucciones_sistema(
                            herramientas.archivo, seleccion
                        )
                        await asyncio.to_thread(
                            preparar_espacio_agente, directorio, instrucciones, modelo.proveedor
                        )
                        respuesta = await self._ia.ejecutar(
                            modelo,
                            esfuerzo,
                            instruccion,
                            instrucciones_sistema=instrucciones,
                            directorio=directorio,
                        )
            except ErrorIALocal as error:
                estado = "error"
                respuesta = str(error)
            # Si se revocó el vínculo o el rol durante la tarea, no entrega la respuesta.
            await self._gestor.registrar_ia(
                acceso[0],
                acceso[1],
                estado,
                modelo.identificador,
                esfuerzo,
                proveedor=modelo.proveedor,
            )
            mensaje = actualizacion.effective_message
            if len(respuesta) <= 3900:
                await mensaje.reply_text(respuesta)
            else:
                await mensaje.reply_document(
                    document=BytesIO(respuesta.encode("utf-8")),
                    filename=f"respuesta_{modelo.proveedor}.md",
                    caption=f"Respuesta de {PROVEEDORES_IA[modelo.proveedor]}.",
                )
        except asyncio.CancelledError:
            with suppress(Exception):
                await self._gestor.registrar_ia(
                    acceso[0],
                    acceso[1],
                    "interrumpida",
                    modelo.identificador,
                    esfuerzo,
                    proveedor=modelo.proveedor,
                )
            raise
        except ErrorHermes:
            registrador.warning("La autorización de IA fue revocada durante la tarea.")
        except Exception:
            registrador.error("No se pudo completar o entregar una tarea de IA.")
