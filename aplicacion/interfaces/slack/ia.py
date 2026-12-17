"""Menú privado y ejecución asíncrona de IA en Slack."""

import asyncio
import logging
import re
import secrets
from contextlib import suppress
from dataclasses import dataclass, field
from time import monotonic
from typing import TYPE_CHECKING

from slack_sdk.web.async_client import AsyncWebClient

from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorHermes
from aplicacion.esquemas.acciones import SeleccionServidores
from aplicacion.servicios.ejecucion_ia import ejecutar_tarea_ia
from aplicacion.servicios.gestor_slack import GestorSlack
from aplicacion.servicios.ia_local import PROVEEDORES_IA, IALocal
from aplicacion.servicios.tipos_ia import ErrorIALocal, ModeloIA

if TYPE_CHECKING:
    from aplicacion.interfaces.slack.bot import ResponderSlack, SolicitudSlack

registrador = logging.getLogger(__name__)
AVISO_MENU = (
    "Elige proveedor, modelo y esfuerzo. Cada instrucción inicia una tarea independiente. "
    "La IA puede usar herramientas locales y SSH sin otra confirmación. "
    "La selección orienta el destino y puedes indicar otro servidor por nombre."
)


@dataclass(slots=True)
class MenuIA:
    modelos: tuple[ModeloIA, ...] = ()
    modelo: ModeloIA | None = None
    codigo: str = field(default_factory=lambda: secrets.token_hex(12))
    creado: float = field(default_factory=monotonic)

    def opciones(self) -> tuple[str, ...]:
        if self.modelo:
            return self.modelo.esfuerzos
        if self.modelos:
            return tuple(m.nombre or m.identificador for m in self.modelos)
        return tuple(PROVEEDORES_IA.values())


@dataclass(slots=True)
class EstadoIASlack:
    menu: MenuIA | None = None
    seleccion: tuple[ModeloIA, str] | None = None
    tarea: asyncio.Task[None] | None = None
    bloqueo: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def activa(self) -> bool:
        return self.tarea is not None and not self.tarea.done()

    async def detener(self) -> None:
        if self.tarea is not None and not self.tarea.done():
            self.tarea.cancel()
            with suppress(asyncio.CancelledError):
                await self.tarea


def _detalle(modelo: ModeloIA, esfuerzo: str) -> str:
    nombre = f"{PROVEEDORES_IA[modelo.proveedor]} · {modelo.identificador}"
    return f"{nombre} · {esfuerzo}" if esfuerzo else nombre


class InterfazIASlack:
    def __init__(self, gestor: GestorSlack, configuracion: Configuracion) -> None:
        self._gestor = gestor
        self._ia = IALocal(configuracion)

    async def autorizar(self, solicitud: "SolicitudSlack", responder: "ResponderSlack") -> bool:
        if not self._ia.configuracion.ia_habilitada:
            texto = "IA deshabilitada. Activa HERMES_IA_HABILITADA en la configuración local."
        elif not self._ia.configuracion.id_propietario_slack:
            texto = "Configura HERMES_ID_PROPIETARIO_SLACK en la instalación local para usar IA."
        else:
            try:
                await self._gestor.registrar_ia(
                    solicitud.identidad_externa, solicitud.identificador_solicitud, "autorizacion"
                )
                return True
            except ErrorHermes as error:
                texto = error.mensaje
        await responder(text=texto, response_type="ephemeral")
        return False

    @staticmethod
    async def _mostrar_menu(
        estado: EstadoIASlack, menu: MenuIA, texto: str, responder: "ResponderSlack"
    ) -> None:
        estado.menu = menu
        opciones = [
            {
                "text": {"type": "plain_text", "text": etiqueta[:75]},
                "value": f"{menu.codigo}:{indice}",
            }
            for indice, etiqueta in enumerate(menu.opciones())
        ]
        await responder(
            text=texto,
            response_type="ephemeral",
            replace_original=bool(menu.modelos or menu.modelo),
            blocks=[
                {"type": "section", "text": {"type": "plain_text", "text": texto}},
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "static_select",
                            "action_id": "hermes_ia",
                            "placeholder": {"type": "plain_text", "text": "Seleccionar"},
                            "options": opciones,
                        }
                    ],
                },
            ],
        )

    @staticmethod
    async def _seleccionar(
        estado: EstadoIASlack, modelo: ModeloIA, esfuerzo: str, responder: "ResponderSlack"
    ) -> None:
        estado.seleccion = (modelo, esfuerzo)
        estado.menu = None
        await responder(
            text=f"IA lista con {_detalle(modelo, esfuerzo)}. Envía /hermes ia <instrucción>.",
            response_type="ephemeral",
            replace_original=True,
        )

    async def elegir(
        self, estado: EstadoIASlack, valor: object, responder: "ResponderSlack"
    ) -> None:
        menu = estado.menu
        opcion = (
            re.fullmatch(r"([a-f0-9]{24}):([0-9]{1,2})", valor) if isinstance(valor, str) else None
        )
        if (
            not menu
            or not opcion
            or opcion[1] != menu.codigo
            or monotonic() - menu.creado > 300
            or int(opcion[2]) >= len(menu.opciones())
        ):
            await responder(
                text="Menú de IA inválido o caducado. Envía /hermes ia.", response_type="ephemeral"
            )
            return
        indice = int(opcion[2])
        # Consume la opción antes de consultar un CLI que puede tardar en responder.
        estado.menu = None
        if menu.modelo:
            await self._seleccionar(estado, menu.modelo, menu.modelo.esfuerzos[indice], responder)
        elif menu.modelos:
            modelo = menu.modelos[indice]
            if modelo.esfuerzos:
                await self._mostrar_menu(
                    estado,
                    MenuIA(modelo=modelo),
                    f"Elige el esfuerzo de {modelo.nombre}.",
                    responder,
                )
            else:
                await self._seleccionar(estado, modelo, "", responder)
        else:
            proveedor = tuple(PROVEEDORES_IA)[indice]
            pendiente = MenuIA()
            estado.menu = pendiente
            try:
                modelos = await self._ia.listar_modelos(proveedor)
            except ErrorIALocal as error:
                if estado.menu is pendiente:
                    estado.menu = None
                    await responder(
                        text=f"{error} Vuelve a abrir /hermes ia.", response_type="ephemeral"
                    )
                return
            if estado.menu is pendiente:
                await self._mostrar_menu(
                    estado,
                    MenuIA(modelos=tuple(modelos)),
                    f"Elige un modelo de {PROVEEDORES_IA[proveedor]}.",
                    responder,
                )

    async def comando(
        self,
        instruccion: str,
        solicitud: "SolicitudSlack",
        estado: EstadoIASlack,
        seleccion: SeleccionServidores | None,
        responder: "ResponderSlack",
        cliente: AsyncWebClient,
    ) -> None:
        if not await self.autorizar(solicitud, responder):
            return
        orden = instruccion.strip().lower()
        if orden in {"", "modelos"}:
            await self._mostrar_menu(estado, MenuIA(), AVISO_MENU, responder)
            return
        async with estado.bloqueo:
            if orden == "estado":
                modelo = (
                    _detalle(*estado.seleccion) if estado.seleccion else "sin modelo seleccionado"
                )
                actividad = "en ejecución" if estado.activa else "sin tarea activa"
                texto = f"IA · {modelo} · {actividad}."
            elif orden == "salir":
                estado.seleccion = estado.menu = None
                texto = "Selección de IA eliminada. Para detener una tarea usa /hermes ia detener."
            elif orden == "detener":
                if estado.activa:
                    await estado.detener()
                    texto = "Tarea de IA detenida. Los cambios ya realizados se conservan."
                else:
                    texto = "No hay una tarea de IA en ejecución."
            elif estado.activa:
                texto = "Ya hay una tarea en curso. Usa /hermes ia estado o /hermes ia detener."
            elif not estado.seleccion:
                texto = "Primero envía /hermes ia y elige proveedor y modelo."
            else:
                modelo, esfuerzo = estado.seleccion
                destino = seleccion.model_copy(deep=True) if seleccion else None
                try:
                    await self._gestor.registrar_ia(
                        solicitud.identidad_externa,
                        solicitud.identificador_solicitud,
                        "iniciada",
                        modelo.identificador,
                        esfuerzo,
                        proveedor=modelo.proveedor,
                    )
                except ErrorHermes as error:
                    await responder(text=error.mensaje, response_type="ephemeral")
                    return
                await responder(
                    text=f"IA en ejecución con {_detalle(modelo, esfuerzo)}. Para interrumpirla usa /hermes ia detener.",
                    response_type="ephemeral",
                )
                estado.tarea = asyncio.create_task(
                    self._ejecutar(solicitud, modelo, esfuerzo, instruccion, destino, cliente)
                )
                return
            await responder(text=texto, response_type="ephemeral")

    async def _ejecutar(
        self,
        solicitud: "SolicitudSlack",
        modelo: ModeloIA,
        esfuerzo: str,
        instruccion: str,
        seleccion: SeleccionServidores | None,
        cliente: AsyncWebClient,
    ) -> None:
        try:
            respuesta = await ejecutar_tarea_ia(
                self._gestor,
                self._ia,
                (
                    solicitud.identidad_externa,
                    solicitud.identificador_solicitud,
                    solicitud.identificador_usuario,
                ),
                modelo,
                esfuerzo,
                instruccion,
                seleccion,
            )
            # El resultado puede llegar después de que caduque la URL de respuesta del comando.
            if len(respuesta) > 3900:
                await cliente.files_upload_v2(
                    channel=solicitud.identificador_canal,
                    filename=f"respuesta_{modelo.proveedor}.md",
                    content=respuesta.encode("utf-8"),
                    initial_comment=f"Respuesta de {_detalle(modelo, esfuerzo)}.",
                )
            else:
                await cliente.chat_postMessage(
                    channel=solicitud.identificador_canal,
                    text=respuesta,
                    mrkdwn=False,
                    parse="none",
                    unfurl_links=False,
                    unfurl_media=False,
                )
        except ErrorHermes:
            registrador.warning("Autorización de IA en Slack revocada antes de la entrega.")
        except Exception as error:
            registrador.error(
                "No se pudo completar o entregar la tarea de IA en Slack. tipo=%s",
                type(error).__name__,
            )
