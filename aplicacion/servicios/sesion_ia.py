"""Herramientas efímeras de IA: identidad de mensajería, servicios comunes y SSH reutilizado."""

import asyncio
import hmac
import json
import secrets
from contextlib import suppress
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from aplicacion.conexiones.errores import ErrorServidorSSHNoDisponible
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorHermes
from aplicacion.esquemas.acciones import (
    SeleccionServidores,
    SolicitudEjecucionAccion,
    SolicitudEjecucionMultiple,
)
from aplicacion.esquemas.monitoreo import ConfigurarMonitoreoServidor
from aplicacion.interfaces.transporte_remoto import TransporteRemoto
from aplicacion.modelos.servidor import Servidor
from aplicacion.seguridad.autenticacion import comprobar_permiso_usuario
from aplicacion.servicios.gestor_acciones import listar_acciones_para_usuario
from aplicacion.servicios.gestor_inventario import listar_servidores
from aplicacion.servicios.gestor_mensajeria import GestorMensajeria
from aplicacion.servicios.tipos_ia import ErrorIALocal


class SolicitudHerramienta(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    token: str = Field(min_length=64, max_length=64)
    metodo: str = Field(pattern=r"^(GET|POST|PUT|PATCH|DELETE)$")
    ruta: str = Field(min_length=1, max_length=2000)
    datos: dict[str, object] | None = None


class ConexionCompartida:
    """Los servicios liberan su préstamo; la sesión cierra la conexión al finalizar."""

    def __init__(self, transporte: TransporteRemoto, semaforo: asyncio.Semaphore) -> None:
        self.transporte = transporte
        self.bloqueo = asyncio.Lock()
        self.semaforo = semaforo
        self.operaciones = 0

    async def ejecutar_comando_controlado(self, *argumentos):
        async with self.semaforo, self.bloqueo:
            self.operaciones += 1
            try:
                return await self.transporte.ejecutar_comando_controlado(*argumentos)
            except ErrorServidorSSHNoDisponible:
                # No repite una mutación: la siguiente solicitud abre una conexión nueva.
                await self.transporte.cerrar()
                raise

    async def cerrar(self) -> None:
        """Conserva la conexión para el siguiente comando de la misma tarea."""


class SesionHerramientasIA:
    """Capacidad local privada, reautorizada por solicitud y válida solo durante una tarea."""

    def __init__(
        self,
        gestor: GestorMensajeria,
        configuracion: Configuracion,
        acceso: tuple[str | int, str | int, str],
        seleccion: SeleccionServidores | None = None,
    ) -> None:
        self.configuracion = configuracion
        self.acceso = acceso
        self.seleccion = seleccion
        self._origen = gestor
        self._conexiones: dict[tuple, ConexionCompartida] = {}
        self._semaforo = asyncio.Semaphore(configuracion.max_concurrencia_acciones_multiples)
        # Conserva la autenticación y auditoría del canal sin cambiar su transporte global.
        self._gestor = copy(gestor)
        self._gestor._fabrica_transporte = self._transporte
        self._token = secrets.token_hex(32)
        self._servidor: asyncio.Server | None = None
        self._temporal: TemporaryDirectory | None = None
        self._clientes: set[asyncio.Task] = set()
        self._solicitudes = 0
        self.archivo: Path | None = None

    @property
    def metricas(self) -> dict[str, int]:
        return {
            "solicitudes": self._solicitudes,
            "conexiones_ssh": len(self._conexiones),
            "operaciones_ssh": sum(c.operaciones for c in self._conexiones.values()),
        }

    def _transporte(self, servidor: Servidor) -> ConexionCompartida:
        # Un cambio de dirección, cuenta o credencial no reutiliza una conexión anterior.
        clave = (
            servidor.id_servidor,
            servidor.direccion,
            servidor.puerto_ssh,
            servidor.usuario_conexion,
            servidor.tipo_credencial,
            servidor.referencia_credencial,
            servidor.huella_clave_host,
        )
        if clave not in self._conexiones:
            self._conexiones[clave] = ConexionCompartida(
                self._origen._fabrica_transporte(servidor), self._semaforo
            )
        return self._conexiones[clave]

    async def __aenter__(self) -> "SesionHerramientasIA":
        try:
            self._temporal = TemporaryDirectory(prefix="hermes-ia-")
            directorio = Path(self._temporal.name)
            socket = directorio / "h.sock"
            self._servidor = await asyncio.start_unix_server(
                self._atender, path=str(socket), limit=131_073
            )
            socket.chmod(0o600)
            self.archivo = directorio / "sesion.json"
            self.archivo.write_text(
                json.dumps({"socket": str(socket), "token": self._token}), encoding="utf-8"
            )
            self.archivo.chmod(0o600)
            return self
        except BaseException as error:
            await self.__aexit__(None, None, None)
            if isinstance(error, OSError):
                raise ErrorIALocal(
                    "No se pudo abrir la sesión local de herramientas de Hermes."
                ) from error
            raise

    async def __aexit__(self, *_argumentos) -> None:
        self._token = ""
        try:
            if self._servidor is not None:
                self._servidor.close()
                await self._servidor.wait_closed()
            clientes = list(self._clientes)
            for tarea in clientes:
                tarea.cancel()
            await asyncio.gather(*clientes, return_exceptions=True)
            await asyncio.gather(
                *(c.transporte.cerrar() for c in self._conexiones.values()), return_exceptions=True
            )
        finally:
            self._token = ""
            if self._temporal is not None:
                self._temporal.cleanup()

    async def _atender(self, lector: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
        tarea = asyncio.current_task()
        self._clientes.add(tarea)
        try:
            try:
                async with asyncio.timeout(315):
                    linea = await asyncio.wait_for(lector.readline(), timeout=5)
                    if len(linea) > 131_072:
                        raise ValueError("solicitud demasiado grande")
                    solicitud = SolicitudHerramienta.model_validate_json(linea)
                    if not self._token or not hmac.compare_digest(solicitud.token, self._token):
                        raise ValueError("sesión no válida")
                    if self._solicitudes >= self.configuracion.max_herramientas_ia_por_tarea:
                        raise ValueError("límite de herramientas alcanzado")
                    self._solicitudes += 1
                    # Mantiene propietario, vínculo, cuenta y rol en vigor en cada operación.
                    await self._origen.registrar_ia(self.acceso[0], self.acceso[1], "herramienta")
                    datos = await self._despachar(solicitud)
                    respuesta = {"ok": True, "datos": datos}
            except ErrorHermes as error:
                respuesta = {"ok": False, "codigo": error.codigo, "mensaje": error.mensaje}
            except (ValueError, ValidationError, TypeError, KeyError):
                respuesta = {
                    "ok": False,
                    "codigo": "herramienta_no_valida",
                    "mensaje": "Revisa la sesión, los límites y los parámetros del catálogo.",
                }
            except (TimeoutError, OSError):
                respuesta = {
                    "ok": False,
                    "codigo": "herramienta_no_disponible",
                    "mensaje": "No se pudo completar la herramienta dentro de sus límites.",
                }
            except Exception:
                respuesta = {
                    "ok": False,
                    "codigo": "error_herramienta",
                    "mensaje": "Hermes no pudo completar la herramienta.",
                }
            salida = json.dumps(respuesta, ensure_ascii=True).encode("utf-8")
            if len(salida) > 4_000_000:
                salida = b'{"ok":false,"codigo":"salida_excedida","mensaje":"Reduce el numero de resultados."}'
            escritor.write(salida + b"\n")
            await escritor.drain()
        except (ConnectionError, OSError):
            pass
        finally:
            escritor.close()
            with suppress(ConnectionError, OSError):
                await escritor.wait_closed()
            self._clientes.discard(tarea)

    async def _despachar(self, solicitud: SolicitudHerramienta) -> object:
        partes = urlsplit(solicitud.ruta)
        if partes.scheme or partes.netloc or partes.fragment:
            raise ValueError("ruta no válida")
        ruta = partes.path
        consulta = parse_qs(partes.query)
        acceso = self.acceso[:2]
        if solicitud.metodo == "GET" and ruta == "/api/v1/ia/estado":
            return {
                "transporte": "ssh",
                "seleccion": self.seleccion.model_dump() if self.seleccion else None,
                "metricas": self.metricas,
            }
        if solicitud.metodo == "GET" and ruta in {"/api/v1/servidores", "/api/v1/acciones"}:
            contexto = self._gestor.crear_contexto(*acceso)
            async with self._gestor._fabrica_sesiones() as sesion:
                usuario = await self._gestor._autenticar(sesion, acceso[0], contexto)
                if ruta.endswith("acciones"):
                    return [
                        a.model_dump(mode="json") for a in listar_acciones_para_usuario(usuario)
                    ]
                await comprobar_permiso_usuario(
                    sesion, None, usuario, "consultar_inventario", contexto
                )
                limite = int(consulta.get("limite", ["50"])[0])
                desplazamiento = int(consulta.get("desplazamiento", ["0"])[0])
                if not 1 <= limite <= 100 or desplazamiento < 0:
                    raise ValueError("paginación no válida")
                servidores = await listar_servidores(
                    sesion, limite=limite, desplazamiento=desplazamiento, solo_activos=True
                )
                return [
                    {
                        "id_servidor": s.id_servidor,
                        "nombre": s.nombre,
                        "sistema_operativo": s.sistema_operativo.value,
                        "direccion": s.direccion,
                        "activo": s.activo,
                    }
                    for s in servidores
                ]
        segmentos = ruta.strip("/").split("/")
        if (
            solicitud.metodo == "POST"
            and len(segmentos) == 6
            and segmentos[:3] == ["api", "v1", "servidores"]
            and segmentos[4] == "acciones"
        ):
            identificador = int(segmentos[3])
            if identificador < 1:
                raise ValueError("identificador no válido")
            resultado = await self._gestor.ejecutar_accion(
                *acceso,
                identificador,
                segmentos[5],
                SolicitudEjecucionAccion.model_validate(solicitud.datos or {}),
            )
            return resultado.model_dump(mode="json")
        if (
            solicitud.metodo == "POST"
            and len(segmentos) == 4
            and segmentos[:3] == ["api", "v1", "acciones-multiples"]
        ):
            resultado = await self._gestor.ejecutar_accion_multiple(
                *acceso,
                segmentos[3],
                SolicitudEjecucionMultiple.model_validate(solicitud.datos or {}),
            )
            return resultado.model_dump(mode="json")
        if solicitud.metodo == "GET" and ruta in {
            "/api/v1/alertas",
            "/api/v1/monitoreo/configuraciones",
        }:
            from aplicacion.modelos.enumeraciones import EstadoAlerta

            estado = consulta.get("estado", ["activa"])[0]
            return await self._gestor.consultar_monitoreo(
                *acceso,
                configuraciones=ruta.endswith("configuraciones"),
                estado=EstadoAlerta(estado),
            )
        if (
            solicitud.metodo == "PUT"
            and len(segmentos) == 5
            and segmentos[:4] == ["api", "v1", "monitoreo", "servidores"]
        ):
            resultado = await self._gestor.configurar_monitoreo(
                *acceso,
                int(segmentos[4]),
                ConfigurarMonitoreoServidor.model_validate(solicitud.datos or {}),
            )
            return resultado.model_dump(mode="json")
        if solicitud.metodo == "GET" and ruta == "/api/v1/grupos":
            return [g.model_dump(mode="json") for g in await self._gestor.consultar_grupos(*acceso)]
        raise ValueError("ruta no disponible en la sesión; usa acciones o SSH explícito")
