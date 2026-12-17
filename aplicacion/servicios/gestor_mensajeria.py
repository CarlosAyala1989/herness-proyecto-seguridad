"""Fachada común del backend para interfaces de mensajería."""

from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aplicacion.acciones.errores import ErrorEjecucionAccion
from aplicacion.acciones.registro import obtener_definicion_accion
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorPermisoDenegado, ErrorServidorInactivo
from aplicacion.esquemas.acciones import (
    ResultadoAccionMultipleRespuesta,
    ResultadoAccionRespuesta,
    SeleccionServidores,
    SolicitudEjecucionAccion,
    SolicitudEjecucionMultiple,
)
from aplicacion.esquemas.archivos import (
    CargaArchivoRespuesta,
    DescargaArchivo,
    InformacionArchivoRespuesta,
)
from aplicacion.esquemas.despliegues import (
    AplicacionAdministradaEnMensajeria,
    AplicacionAdministradaRespuesta,
    DespliegueAplicacionRespuesta,
    EstadoAplicacionRespuesta,
    SolicitudDespliegue,
)
from aplicacion.esquemas.inventario import CrearServidor, GrupoDetalle, ServidorResumen
from aplicacion.esquemas.monitoreo import (
    ConfiguracionMonitoreoRespuesta,
    ConfigurarMonitoreoServidor,
)
from aplicacion.modelos.acceso import Usuario
from aplicacion.modelos.enumeraciones import (
    CanalAuditoria,
    EstadoAlerta,
    ResultadoAuditoria,
    TipoCanalMensajeria,
    TipoRecursoAuditoria,
)
from aplicacion.seguridad.autenticacion import comprobar_permiso_usuario
from aplicacion.servicios import gestor_archivos, gestor_despliegues
from aplicacion.servicios.auditoria import ContextoAuditoria, preparar_registro_auditoria
from aplicacion.servicios.gestor_acciones import (
    comprobar_permisos_adicionales_accion,
    ejecutar_accion_servidor,
)
from aplicacion.servicios.gestor_acciones_multiples import (
    ejecutar_accion_multiple,
    resolver_objetivos_accion_multiple,
)
from aplicacion.servicios.gestor_alta_servidores import (
    AltaSSH,
    completar_alta_simple,
    preparar_alta,
    preparar_alta_simple,
    verificar_y_registrar,
)
from aplicacion.servicios.gestor_conexiones import FabricaTransporteRemoto, obtener_adaptador
from aplicacion.servicios.gestor_configuracion_monitoreo import (
    guardar_configuracion_monitoreo,
    listar_alertas,
    listar_configuraciones_monitoreo,
)
from aplicacion.servicios.gestor_identidades_mensajeria import obtener_usuario_por_identidad
from aplicacion.servicios.gestor_inventario import (
    listar_grupos,
    listar_servidores,
    obtener_servidor,
)


class GestorMensajeria:
    """Expone casos de uso comunes sin incluir objetos propios de cada canal."""

    def __init__(
        self,
        fabrica_sesiones: async_sessionmaker[AsyncSession],
        fabrica_transporte: FabricaTransporteRemoto,
        configuracion: Configuracion,
        tipo_canal: TipoCanalMensajeria,
        canal_auditoria: CanalAuditoria,
        prefijo_solicitud: str,
        max_servidores_mostrados: int,
    ) -> None:
        self._fabrica_sesiones = fabrica_sesiones
        self._fabrica_transporte = fabrica_transporte
        self._configuracion = configuracion
        self._tipo_canal = tipo_canal
        self._canal_auditoria = canal_auditoria
        self._prefijo_solicitud = prefijo_solicitud
        self._max_servidores_mostrados = max_servidores_mostrados

    def crear_contexto(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
    ) -> ContextoAuditoria:
        """Convierte identificadores externos en metadatos de auditoría acotados."""

        return ContextoAuditoria(
            canal=self._canal_auditoria,
            direccion_origen=(f"{self._tipo_canal.value}:{identificador_externo}")[:45],
            identificador_solicitud=(f"{self._prefijo_solicitud}:{identificador_evento}")[:36],
        )

    async def _autenticar(
        self,
        sesion: AsyncSession,
        identificador_externo: str | int,
        contexto: ContextoAuditoria,
    ) -> Usuario:
        return await obtener_usuario_por_identidad(
            sesion,
            self._tipo_canal,
            str(identificador_externo),
            contexto,
        )

    async def registrar_ia(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        estado: str,
        modelo: str = "",
        esfuerzo: str = "",
        proveedor: str = "codex",
    ) -> None:
        """Reautoriza al propietario administrador y audita sin prompts ni respuestas."""
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            # Telegram ya comprueba al propietario y sus delegados en _autenticar.
            autorizado = any(rol.nombre == "administrador" for rol in usuario.roles) and (
                self._tipo_canal != TipoCanalMensajeria.SLACK
                or identificador_externo == self._configuracion.id_propietario_slack
            )
            preparar_registro_auditoria(
                sesion,
                usuario=usuario,
                accion="codex_ia",
                tipo_recurso=TipoRecursoAuditoria.APLICACION,
                resultado=(
                    (ResultadoAuditoria.ERROR if estado == "error" else ResultadoAuditoria.EXITO)
                    if autorizado
                    else ResultadoAuditoria.DENEGADO
                ),
                detalle=(
                    f"Estado={estado[:30]}; proveedor={proveedor[:20]}; modelo={modelo[:100]}; esfuerzo={esfuerzo[:20]}."
                    if autorizado
                    else "IA requiere una identidad autorizada y el rol administrador."
                ),
                contexto=contexto,
            )
            await sesion.commit()
            if not autorizado:
                raise ErrorPermisoDenegado("administrador_ia")

    async def comprobar_acceso(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
    ) -> str:
        """Comprueba el vínculo en cada interacción y devuelve el nombre visible."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            return usuario.nombre_mostrar

    async def consultar_monitoreo(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        *,
        configuraciones: bool = False,
        estado: EstadoAlerta | None = EstadoAlerta.ACTIVA,
    ) -> list[dict[str, object]]:
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "consultar_monitoreo", contexto)
            if configuraciones:
                resultados = await listar_configuraciones_monitoreo(
                    sesion, desplazamiento=0, limite=50
                )
            else:
                resultados = await listar_alertas(
                    sesion, estado=estado, desplazamiento=0, limite=50
                )
            return [r.model_dump(mode="json") for r in resultados]

    async def configurar_monitoreo(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        datos: ConfigurarMonitoreoServidor,
    ) -> ConfiguracionMonitoreoRespuesta:
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "gestionar_monitoreo", contexto)
            return await guardar_configuracion_monitoreo(
                sesion, id_servidor, datos, usuario, None, contexto
            )

    async def consultar_servidores(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
    ) -> list[ServidorResumen]:
        """Lista servidores activos después de autenticar y autorizar."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                "consultar_inventario",
                contexto,
            )
            servidores = await listar_servidores(
                sesion,
                desplazamiento=0,
                limite=self._max_servidores_mostrados,
                solo_activos=True,
            )
            return [ServidorResumen.model_validate(servidor) for servidor in servidores]

    async def consultar_servidor(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
    ) -> ServidorResumen:
        """Valida que el servidor seleccionado exista, esté activo y sea visible."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                "consultar_inventario",
                contexto,
            )
            servidor = await obtener_servidor(sesion, id_servidor)
            if not servidor.activo:
                raise ErrorServidorInactivo()
            return ServidorResumen.model_validate(servidor)

    async def listar_opciones_remotas(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        catalogo: Literal["procesos", "servicios", "grupos"],
    ) -> list[str]:
        """Obtiene solo nombres e identificadores mediante consultas SSH fijas."""
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            permiso = {
                "procesos": "ejecutar_acciones_lectura",
                "servicios": "consultar_servicios",
                "grupos": "consultar_usuarios_sistema",
            }[catalogo]
            await comprobar_permiso_usuario(sesion, None, usuario, permiso, contexto)
            servidor = await obtener_servidor(sesion, id_servidor)
            if not servidor.activo:
                raise ErrorServidorInactivo()
            adaptador = obtener_adaptador(servidor.sistema_operativo)
            comando = {
                "procesos": adaptador.comando_listar_procesos,
                "servicios": adaptador.comando_listar_servicios,
                "grupos": adaptador.comando_listar_grupos,
            }[catalogo]
            transporte = self._fabrica_transporte(servidor)
            try:
                resultado = await transporte.ejecutar_comando_controlado(
                    comando,
                    self._configuracion.tiempo_operacion_ssh_segundos,
                    self._configuracion.limite_salida_ssh_bytes,
                )
            finally:
                await transporte.cerrar()
            if resultado.codigo_salida != 0:
                raise ErrorEjecucionAccion(resultado.codigo_salida)
            return [linea.strip() for linea in resultado.salida.splitlines() if linea.strip()][:250]

    async def registrar_servidor(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        datos: CrearServidor,
    ) -> ServidorResumen:
        """Da de alta el servidor únicamente después de comprobar acceso y SSH."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await self._autorizar_alta(sesion, usuario, contexto)
            await preparar_alta(sesion, datos, self._configuracion)
            servidor = await verificar_y_registrar(
                sesion, datos, usuario, self._configuracion, self._fabrica_transporte, contexto
            )
            return ServidorResumen.model_validate(servidor)

    @staticmethod
    async def _autorizar_alta(
        sesion: AsyncSession, usuario: Usuario, contexto: ContextoAuditoria
    ) -> None:
        for permiso in ("gestionar_inventario", "comprobar_conexion"):
            await comprobar_permiso_usuario(sesion, None, usuario, permiso, contexto)

    async def iniciar_registro(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        datos: CrearServidor,
    ) -> AltaSSH:
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await self._autorizar_alta(sesion, usuario, contexto)
            return await preparar_alta_simple(sesion, datos, self._configuracion)

    async def finalizar_registro(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        alta: AltaSSH,
        contrasena: str,
    ) -> ServidorResumen:
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await self._autorizar_alta(sesion, usuario, contexto)
            servidor = await completar_alta_simple(
                sesion,
                alta,
                usuario,
                self._configuracion,
                contrasena,
                self._fabrica_transporte,
                contexto,
            )
            return ServidorResumen.model_validate(servidor)

    async def consultar_grupos(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
    ) -> list[GrupoDetalle]:
        """Lista grupos después de aplicar autenticación y permiso de inventario."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                "consultar_inventario",
                contexto,
            )
            grupos = await listar_grupos(
                sesion,
                desplazamiento=0,
                limite=self._max_servidores_mostrados,
            )
            return [GrupoDetalle.model_validate(grupo) for grupo in grupos]

    async def comprobar_seleccion_multiple(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        seleccion: SeleccionServidores,
    ) -> int:
        """Valida una selección dinámica antes de conservarla en la conversación."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                "consultar_inventario",
                contexto,
            )
            objetivos = await resolver_objetivos_accion_multiple(
                sesion,
                seleccion,
                self._configuracion.max_servidores_accion_multiple,
            )
            return len(objetivos)

    async def ejecutar_accion(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        codigo_accion: str,
        datos: SolicitudEjecucionAccion,
    ) -> ResultadoAccionRespuesta:
        """Delega en el motor común y conserva el canal de origen."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            return await ejecutar_accion_servidor(
                sesion,
                id_servidor,
                codigo_accion,
                datos,
                usuario,
                None,
                self._fabrica_transporte,
                self._configuracion,
                contexto,
            )

    async def ejecutar_accion_multiple(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        codigo_accion: str,
        datos: SolicitudEjecucionMultiple,
    ) -> ResultadoAccionMultipleRespuesta:
        """Reutiliza el orquestador común y conserva el canal en cada auditoría."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            return await ejecutar_accion_multiple(
                sesion,
                self._fabrica_sesiones,
                codigo_accion,
                datos,
                usuario,
                None,
                self._fabrica_transporte,
                self._configuracion,
                contexto,
            )

    async def comprobar_accion_sensible(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        codigo_accion: str,
        datos: SolicitudEjecucionAccion | None = None,
    ) -> ServidorResumen:
        """Autoriza y valida una acción antes de mostrar su confirmación."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        definicion = obtener_definicion_accion(codigo_accion)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                definicion.codigo_permiso,
                contexto,
            )
            parametros = definicion.validar_parametros(
                (datos or SolicitudEjecucionAccion()).parametros
            )
            await comprobar_permisos_adicionales_accion(
                sesion,
                None,
                usuario,
                definicion,
                parametros,
                contexto,
            )
            servidor = await obtener_servidor(sesion, id_servidor)
            if not servidor.activo:
                raise ErrorServidorInactivo()
            return ServidorResumen.model_validate(servidor)

    async def comprobar_accion_sensible_multiple(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        codigo_accion: str,
        datos: SolicitudEjecucionMultiple,
    ) -> tuple[SeleccionServidores, int]:
        """Autoriza una acción sensible y fija sus miembros antes de confirmar."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        definicion = obtener_definicion_accion(codigo_accion)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion,
                None,
                usuario,
                definicion.codigo_permiso,
                contexto,
            )
            parametros = definicion.validar_parametros(datos.parametros)
            await comprobar_permisos_adicionales_accion(
                sesion,
                None,
                usuario,
                definicion,
                parametros,
                contexto,
            )
            objetivos = await resolver_objetivos_accion_multiple(
                sesion,
                datos.seleccion,
                self._configuracion.max_servidores_accion_multiple,
            )
            seleccion_fijada = SeleccionServidores(
                ids_servidores=[objetivo.id_servidor for objetivo in objetivos]
            )
            return seleccion_fijada, len(objetivos)

    async def consultar_informacion_archivo(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        ruta_remota: str,
    ) -> InformacionArchivoRespuesta:
        """Autoriza y delega una consulta SFTP al backend común."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "consultar_archivos", contexto)
            return await gestor_archivos.consultar_informacion_archivo(
                sesion,
                id_servidor,
                ruta_remota,
                usuario,
                self._fabrica_transporte,
                self._configuracion,
                contexto=contexto,
            )

    async def descargar_archivo(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        ruta_remota: str,
    ) -> DescargaArchivo:
        """Autoriza una descarga y conserva el canal en auditoría."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "descargar_archivos", contexto)
            return await gestor_archivos.descargar_archivo(
                sesion,
                id_servidor,
                ruta_remota,
                usuario,
                self._fabrica_transporte,
                self._configuracion,
                contexto=contexto,
            )

    async def cargar_archivo(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_servidor: int,
        ruta_remota: str,
        contenido: bytes,
    ) -> CargaArchivoRespuesta:
        """Carga con creación exclusiva; mensajería nunca sobrescribe implícitamente."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "cargar_archivos", contexto)
            return await gestor_archivos.cargar_archivo(
                sesion,
                id_servidor,
                ruta_remota,
                contenido,
                False,
                usuario,
                self._fabrica_transporte,
                self._configuracion,
                contexto=contexto,
            )

    async def consultar_aplicaciones(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
    ) -> list[AplicacionAdministradaEnMensajeria]:
        """Lista aplicaciones después de autenticar y aplicar el permiso común."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion, None, usuario, "consultar_aplicaciones", contexto
            )
            aplicaciones = await gestor_despliegues.listar_aplicaciones(
                sesion,
                desplazamiento=0,
                limite=self._max_servidores_mostrados,
            )
            return [
                AplicacionAdministradaEnMensajeria.model_validate(aplicacion)
                for aplicacion in aplicaciones
            ]

    async def consultar_estado_aplicacion(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
    ) -> EstadoAplicacionRespuesta:
        """Consulta archivo y servicio mediante el mismo caso de uso que la API."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion, None, usuario, "consultar_aplicaciones", contexto
            )
            return await gestor_despliegues.consultar_estado_aplicacion(
                sesion,
                id_aplicacion,
                self._fabrica_transporte,
                self._configuracion,
            )

    async def comprobar_despliegue(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
        datos: SolicitudDespliegue,
    ) -> AplicacionAdministradaRespuesta:
        """Autoriza y fija los datos antes de mostrar un desafío efímero."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion, None, usuario, "desplegar_aplicaciones", contexto
            )
            aplicacion = await gestor_despliegues.obtener_aplicacion(sesion, id_aplicacion)
            gestor_despliegues.validar_preparacion_despliegue(aplicacion, datos)
            return AplicacionAdministradaRespuesta.model_validate(aplicacion)

    async def desplegar_aplicacion(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
        datos: SolicitudDespliegue,
    ) -> DespliegueAplicacionRespuesta:
        """Ejecuta un despliegue confirmado y conserva el canal en auditoría."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(
                sesion, None, usuario, "desplegar_aplicaciones", contexto
            )
            despliegue = await gestor_despliegues.desplegar_aplicacion(
                sesion,
                id_aplicacion,
                datos,
                usuario,
                self._fabrica_transporte,
                self._configuracion,
                contexto=contexto,
            )
            return DespliegueAplicacionRespuesta.model_validate(despliegue)

    async def comprobar_reversion_despliegue(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
        id_despliegue: int,
    ) -> AplicacionAdministradaRespuesta:
        """Autoriza una reversión y exige que corresponda a la versión vigente."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "revertir_despliegues", contexto)
            aplicacion = await gestor_despliegues.obtener_aplicacion(sesion, id_aplicacion)
            await gestor_despliegues.validar_preparacion_reversion(
                sesion, aplicacion, id_despliegue
            )
            return AplicacionAdministradaRespuesta.model_validate(aplicacion)

    async def consultar_despliegues_revertibles(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
    ) -> list[DespliegueAplicacionRespuesta]:
        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "revertir_despliegues", contexto)
            despliegues = await gestor_despliegues.listar_despliegues(
                sesion,
                id_aplicacion,
                desplazamiento=0,
                limite=self._max_servidores_mostrados,
                solo_revertibles=True,
            )
            return [DespliegueAplicacionRespuesta.model_validate(item) for item in despliegues]

    async def revertir_despliegue(
        self,
        identificador_externo: str | int,
        identificador_evento: str | int,
        id_aplicacion: int,
        id_despliegue: int,
    ) -> DespliegueAplicacionRespuesta:
        """Restaura el punto previo después de una confirmación del canal."""

        contexto = self.crear_contexto(identificador_externo, identificador_evento)
        async with self._fabrica_sesiones() as sesion:
            usuario = await self._autenticar(sesion, identificador_externo, contexto)
            await comprobar_permiso_usuario(sesion, None, usuario, "revertir_despliegues", contexto)
            despliegue = await gestor_despliegues.revertir_despliegue(
                sesion,
                id_aplicacion,
                id_despliegue,
                usuario,
                self._fabrica_transporte,
                self._configuracion,
                True,
                contexto=contexto,
            )
            return DespliegueAplicacionRespuesta.model_validate(despliegue)
