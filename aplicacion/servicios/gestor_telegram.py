"""Fachada del backend común configurada para Telegram."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorIdentidadMensajeriaNoAutorizada
from aplicacion.modelos.acceso import Usuario
from aplicacion.modelos.enumeraciones import (
    CanalAuditoria,
    ResultadoAuditoria,
    TipoCanalMensajeria,
    TipoRecursoAuditoria,
)
from aplicacion.servicios.auditoria import ContextoAuditoria, preparar_registro_auditoria
from aplicacion.servicios.gestor_conexiones import FabricaTransporteRemoto
from aplicacion.servicios.gestor_mensajeria import GestorMensajeria


class GestorTelegram(GestorMensajeria):
    """Configura identidad, límites y auditoría del canal Telegram."""

    def __init__(
        self,
        fabrica_sesiones: async_sessionmaker[AsyncSession],
        fabrica_transporte: FabricaTransporteRemoto,
        configuracion: Configuracion,
    ) -> None:
        super().__init__(
            fabrica_sesiones,
            fabrica_transporte,
            configuracion,
            TipoCanalMensajeria.TELEGRAM,
            CanalAuditoria.TELEGRAM,
            "tg",
            configuracion.max_servidores_mostrados_telegram,
        )

    async def _autenticar(
        self,
        sesion: AsyncSession,
        identificador_externo: str | int,
        contexto: ContextoAuditoria,
    ) -> Usuario:
        """Admite el propietario y sus IDs delegados, siempre con su vínculo Hermes activo."""

        propietario = self._configuracion.id_propietario_telegram
        identificador = str(identificador_externo)
        identificadores_adicionales = {
            str(valor) for valor in self._configuracion.ids_adicionales_telegram
        }
        es_adicional = identificador in identificadores_adicionales
        if propietario is None or (identificador != str(propietario) and not es_adicional):
            preparar_registro_auditoria(
                sesion,
                usuario=None,
                accion="autenticar_identidad_mensajeria",
                tipo_recurso=TipoRecursoAuditoria.AUTENTICACION,
                resultado=ResultadoAuditoria.DENEGADO,
                detalle="La identidad no corresponde al propietario ni a un ID adicional de Telegram.",
                contexto=contexto,
            )
            await sesion.commit()
            raise ErrorIdentidadMensajeriaNoAutorizada()
        # Los IDs adicionales comparten la cuenta Hermes del propietario. El contexto
        # conserva el ID real de Telegram para que la auditoría distinga al remitente.
        identificador_vinculado = propietario if es_adicional else identificador_externo
        return await super()._autenticar(sesion, identificador_vinculado, contexto)
