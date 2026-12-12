"""Opciones paginadas y vinculadas a un menú efímero de Telegram."""

import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from time import monotonic

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.ext import CallbackContext, filters

OPCIONES_POR_PAGINA = 8
CLAVE_MENU = "menu_telegram"
CLAVE_DATOS_DESPLIEGUE = "datos_despliegue"
TEXTO_DATOS_DESPLIEGUE = "Responde con la versión y la ruta del artefacto para "
AccesoTelegram = tuple[int, int, str]
ValorMenu = int | str
AccionMenu = Callable[[Update, CallbackContext, AccesoTelegram, ValorMenu], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class MenuTelegram:
    titulo: str
    opciones: list[tuple[str, ValorMenu]]
    elegir: AccionMenu
    codigo: str = field(default_factory=lambda: secrets.token_hex(8))
    vence_en: float = field(default_factory=lambda: monotonic() + 300)

    def pagina(self, numero: int) -> tuple[str, InlineKeyboardMarkup] | None:
        paginas = (len(self.opciones) + OPCIONES_POR_PAGINA - 1) // OPCIONES_POR_PAGINA
        if not 0 <= numero < paginas:
            return None
        inicio = numero * OPCIONES_POR_PAGINA
        botones = [
            [InlineKeyboardButton(etiqueta[:64], callback_data=f"menu:{self.codigo}:e:{indice}")]
            for indice, (etiqueta, _) in enumerate(
                self.opciones[inicio : inicio + OPCIONES_POR_PAGINA], inicio
            )
        ]
        navegacion = []
        if numero > 0:
            navegacion.append(
                InlineKeyboardButton("Anterior", callback_data=f"menu:{self.codigo}:p:{numero - 1}")
            )
        if numero + 1 < paginas:
            navegacion.append(
                InlineKeyboardButton(
                    "Siguiente", callback_data=f"menu:{self.codigo}:p:{numero + 1}"
                )
            )
        if navegacion:
            botones.append(navegacion)
        botones.append([InlineKeyboardButton("Cancelar", callback_data=f"menu:{self.codigo}:c:0")])
        titulo = self.titulo
        if paginas > 1:
            titulo = f"{titulo}\nPágina {numero + 1} de {paginas}."
        return titulo, InlineKeyboardMarkup(botones)


@dataclass(frozen=True, slots=True)
class DatosDesplieguePendientes:
    id_aplicacion: int
    id_mensaje: int
    vence_en: float = field(default_factory=lambda: monotonic() + 300)


class RespuestaDatosDespliegue(filters.MessageFilter):
    """Impide que una respuesta al formulario llegue al modo /ia."""

    def filter(self, mensaje: Message) -> bool:
        aviso = mensaje.reply_to_message
        return bool(
            aviso is not None
            and aviso.from_user is not None
            and aviso.from_user.is_bot
            and (aviso.text or "").startswith(TEXTO_DATOS_DESPLIEGUE)
        )
