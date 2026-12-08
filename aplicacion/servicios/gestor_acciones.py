"""Autorización, ejecución y auditoría del registro cerrado de acciones."""

from hashlib import sha256

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from aplicacion.acciones.errores import ErrorParametrosAccion
from aplicacion.acciones.registro import (
    DefinicionAccion,
    ParametrosAccion,
    ParametrosComandoSSH,
    listar_definiciones_acciones,
    obtener_definicion_accion,
)
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorConfirmacionRequerida, ErrorHermes, ErrorServidorInactivo
from aplicacion.esquemas.acciones import (
    AccionDisponibleRespuesta,
    ResultadoAccionRespuesta,
    SolicitudEjecucionAccion,
)
from aplicacion.modelos.acceso import Usuario
from aplicacion.modelos.enumeraciones import ResultadoAuditoria, TipoRecursoAuditoria
from aplicacion.modelos.servidor import Servidor
from aplicacion.seguridad.autenticacion import comprobar_permiso_usuario
from aplicacion.servicios.auditoria import ContextoAuditoria, preparar_registro_auditoria
from aplicacion.servicios.gestor_conexiones import (
    FabricaTransporteRemoto,
    obtener_adaptador,
)
from aplicacion.servicios.gestor_inventario import obtener_servidor


async def comprobar_permisos_adicionales_accion(
    sesion: AsyncSession,
    solicitud: Request | None,
    usuario: Usuario,
    definicion: DefinicionAccion,
    parametros: ParametrosAccion,
    contexto_auditoria: ContextoAuditoria | None = None,
) -> None:
    """Aplica permisos reforzados derivados de parámetros ya validados."""

    for codigo_permiso in definicion.obtener_permisos_adicionales(parametros):
        await comprobar_permiso_usuario(
            sesion,
            solicitud,
            usuario,
            codigo_permiso,
            contexto_auditoria,
        )


def listar_acciones_para_usuario(usuario: Usuario) -> list[AccionDisponibleRespuesta]:
    """Filtra ayuda según los permisos persistentes del usuario."""

    permisos = {permiso.codigo for rol in usuario.roles for permiso in rol.permisos}
    return [
        AccionDisponibleRespuesta(
            codigo=definicion.codigo,
            descripcion=definicion.descripcion,
            requiere_confirmacion=definicion.requiere_confirmacion,
            esquema_parametros=definicion.modelo_parametros.model_json_schema(),
        )
        for definicion in listar_definiciones_acciones()
        if definicion.codigo_permiso in permisos
        and set(definicion.codigos_permisos_adicionales).issubset(permisos)
    ]


async def _auditar_resultado(
    sesion: AsyncSession,
    solicitud: Request | None,
    contexto_auditoria: ContextoAuditoria | None,
    usuario: Usuario,
    servidor: Servidor,
    definicion: DefinicionAccion,
    resultado: ResultadoAuditoria,
    detalle: str,
) -> None:
    preparar_registro_auditoria(
        sesion,
        usuario=usuario,
        accion=f"ejecutar_accion_{definicion.codigo.value}",
        tipo_recurso=TipoRecursoAuditoria.SERVIDOR,
        id_recurso=servidor.id_servidor,
        resultado=resultado,
        solicitud=solicitud,
        detalle=detalle,
        contexto=contexto_auditoria,
    )
    await sesion.commit()


async def ejecutar_accion_servidor(
    sesion: AsyncSession,
    id_servidor: int,
    codigo_accion: str,
    datos_solicitud: SolicitudEjecucionAccion,
    usuario: Usuario,
    solicitud: Request | None,
    fabrica_transporte: FabricaTransporteRemoto,
    configuracion: Configuracion,
    contexto_auditoria: ContextoAuditoria | None = None,
) -> ResultadoAccionRespuesta:
    """Ejecuta solo una definición registrada, autorizada y validada."""

    definicion = obtener_definicion_accion(codigo_accion)
    await comprobar_permiso_usuario(
        sesion,
        solicitud,
        usuario,
        definicion.codigo_permiso,
        contexto_auditoria,
    )
    servidor = await obtener_servidor(sesion, id_servidor)
    if not servidor.activo:
        await _auditar_resultado(
            sesion,
            solicitud,
            contexto_auditoria,
            usuario,
            servidor,
            definicion,
            ResultadoAuditoria.DENEGADO,
            "El servidor está inactivo en el inventario.",
        )
        raise ErrorServidorInactivo()

    try:
        parametros = definicion.validar_parametros(datos_solicitud.parametros)
    except ErrorParametrosAccion:
        await _auditar_resultado(
            sesion,
            solicitud,
            contexto_auditoria,
            usuario,
            servidor,
            definicion,
            ResultadoAuditoria.ERROR,
            "Parámetros de acción rechazados.",
        )
        raise

    await comprobar_permisos_adicionales_accion(
        sesion,
        solicitud,
        usuario,
        definicion,
        parametros,
        contexto_auditoria,
    )

    if definicion.requiere_confirmacion and not datos_solicitud.confirmar:
        await _auditar_resultado(
            sesion,
            solicitud,
            contexto_auditoria,
            usuario,
            servidor,
            definicion,
            ResultadoAuditoria.DENEGADO,
            "La acción sensible no recibió confirmación explícita.",
        )
        raise ErrorConfirmacionRequerida()

    adaptador = obtener_adaptador(servidor.sistema_operativo)
    accion_preparada = adaptador.preparar_accion(definicion.codigo, parametros)
    if isinstance(parametros, ParametrosComandoSSH):
        preparar_registro_auditoria(
            sesion,
            usuario=usuario,
            accion="autorizar_comando_ssh",
            tipo_recurso=TipoRecursoAuditoria.SERVIDOR,
            id_recurso=servidor.id_servidor,
            resultado=ResultadoAuditoria.EXITO,
            solicitud=solicitud,
            contexto=contexto_auditoria,
            detalle=f"Script SHA256={sha256(parametros.comando.encode()).hexdigest()}; plazo={parametros.tiempo_limite_segundos}s.",
        )
        await sesion.commit()
    transporte = fabrica_transporte(servidor)
    try:
        resultado_remoto = await transporte.ejecutar_comando_controlado(
            accion_preparada.comando,
            parametros.tiempo_limite_segundos
            if isinstance(parametros, ParametrosComandoSSH)
            else configuracion.tiempo_operacion_ssh_segundos,
            parametros.limite_salida_bytes
            if isinstance(parametros, ParametrosComandoSSH)
            else configuracion.limite_salida_ssh_bytes,
        )
        resultado_normalizado = adaptador.interpretar_accion(
            definicion.codigo,
            resultado_remoto,
        )
    except ErrorHermes as error:
        await _auditar_resultado(
            sesion,
            solicitud,
            contexto_auditoria,
            usuario,
            servidor,
            definicion,
            ResultadoAuditoria.ERROR,
            f"Acción fallida con código {error.codigo}.",
        )
        raise
    finally:
        await transporte.cerrar()

    await _auditar_resultado(
        sesion,
        solicitud,
        contexto_auditoria,
        usuario,
        servidor,
        definicion,
        ResultadoAuditoria.ERROR
        if resultado_normalizado.get("exito") is False
        else ResultadoAuditoria.EXITO,
        (
            f"Script SHA256={sha256(parametros.comando.encode()).hexdigest()}; salida={resultado_remoto.codigo_salida}."
            if isinstance(parametros, ParametrosComandoSSH)
            else "Acción autorizada completada."
        ),
    )
    return ResultadoAccionRespuesta(
        id_servidor=servidor.id_servidor,
        nombre_servidor=servidor.nombre,
        sistema_operativo=servidor.sistema_operativo,
        accion=definicion.codigo,
        datos=resultado_normalizado,
        estado="error" if resultado_normalizado.get("exito") is False else "completada",
        duracion_ms=round(resultado_remoto.duracion_segundos * 1000, 2),
    )
