"""Operaciones reales sobre procesos de prueba y contratos para agentes."""

import asyncio
import json
import shlex
from base64 import b64decode
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from aplicacion.acciones.errores import ErrorParametrosAccion, ErrorRespuestaAccionNoValida
from aplicacion.acciones.registro import CodigoAccion, obtener_definicion_accion
from aplicacion.adaptadores.linux import AdaptadorLinux
from aplicacion.adaptadores.operaciones import ACCIONES_OPERACION
from aplicacion.adaptadores.recursos.operaciones_linux import datos_proceso
from aplicacion.adaptadores.windows import AdaptadorWindows
from aplicacion.comandos.hermes import catalogo_local, crear_analizador, preparar_peticion
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorConfirmacionRequerida, ErrorHermes, ErrorPermisoDenegado
from aplicacion.esquemas.acciones import SolicitudEjecucionAccion
from aplicacion.interfaces.operaciones import interpretar_operacion_chat, interpretar_umbrales
from aplicacion.interfaces.transporte_remoto import ResultadoEjecucionRemota
from aplicacion.servicios.cliente_api import (
    ConfiguracionCliente,
    ErrorClienteHermes,
    cargar_cliente,
    solicitar_api,
    validar_ruta_api,
)
from aplicacion.servicios.gestor_acciones import (
    ejecutar_accion_servidor,
    listar_acciones_para_usuario,
)
from aplicacion.servicios.ia_local import IALocal


def test_catalogo_api_filtra_permisos_y_expone_esquema_validado():
    usuario = SimpleNamespace(
        roles=[SimpleNamespace(permisos=[SimpleNamespace(codigo="consultar_diagnostico")])]
    )
    acciones = {a.codigo: a for a in listar_acciones_para_usuario(usuario)}
    assert CodigoAccion.OBTENER_CAPACIDAD in acciones
    assert CodigoAccion.DETENER_PROCESO not in acciones
    assert (
        acciones[CodigoAccion.OBTENER_CAPACIDAD].esquema_parametros["additionalProperties"] is False
    )


async def test_backend_no_abre_ssh_si_falta_permiso_o_confirmacion(monkeypatch):
    sesion = SimpleNamespace(add=Mock(), commit=AsyncMock())
    usuario = SimpleNamespace(id_usuario=1, nombre_usuario="operador", roles=[])
    fabrica = Mock()
    with pytest.raises(ErrorPermisoDenegado):
        await ejecutar_accion_servidor(
            sesion, 1, "detener_proceso", SolicitudEjecucionAccion(), usuario, None, fabrica, None
        )
    fabrica.assert_not_called()
    usuario.roles = [SimpleNamespace(permisos=[SimpleNamespace(codigo="gestionar_procesos")])]
    monkeypatch.setattr(
        "aplicacion.servicios.gestor_acciones.obtener_servidor",
        AsyncMock(return_value=SimpleNamespace(id_servidor=1, activo=True)),
    )
    with pytest.raises(ErrorConfirmacionRequerida):
        await ejecutar_accion_servidor(
            sesion,
            1,
            "detener_proceso",
            SolicitudEjecucionAccion(parametros={"id_proceso": 200, "identidad_inicio": "abc"}),
            usuario,
            None,
            fabrica,
            None,
        )
    fabrica.assert_not_called()


async def ejecutar_linux(codigo: str, parametros: dict | None = None) -> dict:
    definicion = obtener_definicion_accion(codigo)
    adaptador = AdaptadorLinux()
    orden = adaptador.preparar_accion(
        definicion.codigo, definicion.validar_parametros(parametros or {})
    )
    proceso = await asyncio.create_subprocess_exec(
        *shlex.split(orden.comando), stdout=-1, stderr=-1
    )
    salida, error = await asyncio.wait_for(proceso.communicate(), 10)
    return adaptador.interpretar_accion(
        definicion.codigo,
        ResultadoEjecucionRemota(proceso.returncode, salida.decode(), error.decode(), 0.01),
    )


async def test_capacidad_real_informa_totales_y_no_suma_volumenes():
    datos = await ejecutar_linux("obtener_capacidad")
    assert datos["memoria_total_bytes"] > 0
    assert 0 <= datos["memoria_disponible_bytes"] <= datos["memoria_total_bytes"]
    assert datos["cpu_logicas"] >= 1
    assert any(v["montaje"] == "/" for v in datos["volumenes"])
    for volumen in datos["volumenes"]:
        assert 0 <= volumen["disponible_bytes"] <= volumen["total_bytes"]


async def test_listado_incluye_identidad_del_proceso_y_no_argumentos_secretos():
    proceso = await asyncio.create_subprocess_exec("/bin/sleep", "60")
    try:
        datos = await ejecutar_linux("listar_procesos", {"limite": 100})
        assert 0 < len(datos["procesos"]) <= 100
        assert datos["total"] >= len(datos["procesos"])
        assert [p["memoria_bytes"] for p in datos["procesos"]] == sorted(
            (p["memoria_bytes"] for p in datos["procesos"]), reverse=True
        )
        fila = datos_proceso(proceso.pid)[0]
        assert fila["identidad_inicio"] and fila["nombre"] == "sleep"
        assert all("argumentos" not in p and p["identidad_inicio"] for p in datos["procesos"])
    finally:
        proceso.terminate()
        await proceso.wait()


async def test_detener_rechaza_identidad_vieja_y_solo_termina_el_proceso_validado():
    proceso = await asyncio.create_subprocess_exec("/bin/sleep", "60")
    try:
        with pytest.raises(ErrorHermes) as error:
            await ejecutar_linux(
                "detener_proceso",
                {"id_proceso": proceso.pid, "identidad_inicio": "identidad-obsoleta"},
            )
        assert error.value.codigo == "proceso_cambiado"
        assert proceso.returncode is None
        identidad = datos_proceso(proceso.pid)[0]["identidad_inicio"]
        respuesta = await ejecutar_linux(
            "detener_proceso", {"id_proceso": proceso.pid, "identidad_inicio": identidad}
        )
        assert respuesta == {"id_proceso": proceso.pid, "estado": "senal_enviada", "forzado": False}
        await asyncio.wait_for(proceso.wait(), 3)
        assert proceso.returncode == -15
    finally:
        if proceso.returncode is None:
            proceso.terminate()
            await proceso.wait()


@pytest.mark.parametrize(
    "parametros",
    [
        {"id_proceso": 1, "identidad_inicio": "x"},
        {"id_proceso": -10, "identidad_inicio": "x"},
        {"id_proceso": 123, "identidad_inicio": "x; shutdown"},
        {"id_proceso": True, "identidad_inicio": "x"},
        {"id_proceso": 123},
        {"id_proceso": 123, "identidad_inicio": "x", "forzar": "true"},
    ],
)
def test_detener_exige_parametros_exactos_sin_inyeccion(parametros):
    with pytest.raises(ErrorParametrosAccion):
        obtener_definicion_accion("detener_proceso").validar_parametros(parametros)


@pytest.mark.parametrize("codigo", ACCIONES_OPERACION)
def test_windows_emite_json_y_codifica_datos_en_lugar_de_interpolar_comandos(codigo):
    definicion = obtener_definicion_accion(codigo)
    parametros = (
        {"id_proceso": 200, "identidad_inicio": "1234"} if codigo == "detener_proceso" else {}
    )
    orden = AdaptadorWindows().preparar_accion(codigo, definicion.validar_parametros(parametros))
    guion = b64decode(orden.comando.split()[-1]).decode("utf-16-le")
    assert f"HERMES_ACCION={codigo.value}" in guion
    assert "ConvertTo-Json" in guion
    if codigo == "detener_proceso":
        assert "$p.Handle" in guion and "$p.StartTime" in guion
        assert "proceso_protegido" in guion


@pytest.mark.parametrize("datos", [None, [], {"cpu_logicas": -1}, {"procesos": [], "total": -1}])
def test_no_acepta_resultados_remotos_incompatibles(datos):
    resultado = ResultadoEjecucionRemota(
        0, "HERMES_ACCION=obtener_capacidad\n" + json.dumps(datos), "secreto", 0
    )
    with pytest.raises(ErrorRespuestaAccionNoValida):
        AdaptadorLinux().interpretar_accion(CodigoAccion.OBTENER_CAPACIDAD, resultado)


def test_catalogo_explicita_permisos_confirmaciones_y_esquemas_para_agentes():
    acciones = {d["codigo"]: d for d in catalogo_local()}
    assert {c.value for c in ACCIONES_OPERACION}.issubset(acciones)
    detener = acciones["detener_proceso"]
    assert detener["permiso"] == "gestionar_procesos" and detener["requiere_confirmacion"]
    assert set(detener["esquema_parametros"]["required"]) == {"id_proceso", "identidad_inicio"}


def test_cli_rechaza_cambios_sin_confirmacion_y_construye_solicitudes_multiples():
    parser = crear_analizador()
    with pytest.raises(ErrorClienteHermes, match="--confirmar"):
        preparar_peticion(
            parser.parse_args(
                [
                    "accion",
                    "detener_proceso",
                    "--servidor",
                    "1",
                    "--parametros",
                    '{"id_proceso":123,"identidad_inicio":"abc"}',
                ]
            )
        )
    metodo, ruta, cuerpo = preparar_peticion(
        parser.parse_args(["accion", "obtener_capacidad", "--servidores", "1", "2"])
    )
    assert metodo == "POST" and ruta == "/api/v1/acciones-multiples/obtener_capacidad"
    assert cuerpo["seleccion"] == {"ids_servidores": [1, 2], "todos": False}
    with pytest.raises(ErrorClienteHermes):
        preparar_peticion(
            parser.parse_args(
                ["solicitar", "PUT", "/api/v1/monitoreo/servidores/1", "--datos", "{}"]
            )
        )


@pytest.mark.parametrize(
    "ruta",
    [
        "https://otro.example/api/v1/servidores",
        "//otro.example/api/v1/x",
        "/api/v1/../../secreto",
        "/api/v1/%2e%2e/secreto",
        "/salud",
    ],
)
def test_cliente_confina_peticiones_a_rutas_de_hermes(ruta):
    with pytest.raises(ErrorClienteHermes):
        validar_ruta_api(ruta)


@pytest.mark.parametrize(
    "url", ["http://servidor.example", "https://usuario:clave@example.com", "file:///tmp/archivo"]
)
def test_cliente_valida_destino_y_no_permite_credenciales_en_la_url(url):
    with pytest.raises(ValidationError):
        ConfiguracionCliente(url=url, usuario="agente", contrasena="privada")


def test_cliente_exige_archivo_privado_y_no_incluye_secretos_en_errores(tmp_path):
    ruta = tmp_path / "cliente.json"
    ruta.write_text('{"usuario":"agente","contrasena":"secreto-de-prueba"}')
    ruta.chmod(0o644)
    with pytest.raises(ErrorClienteHermes) as error:
        cargar_cliente(ruta)
    assert "secreto-de-prueba" not in str(error.value)
    ruta.chmod(0o600)
    assert cargar_cliente(ruta).contrasena.get_secret_value() == "secreto-de-prueba"


def test_comandos_y_umbrales_validan_y_conservan_confirmacion():
    assert interpretar_operacion_chat("capacidad", [])[0] == "obtener_capacidad"
    codigo, datos, sensible = interpretar_operacion_chat(
        "detener_proceso", ["123", "abc", "forzar"]
    )
    assert sensible and codigo == "detener_proceso" and datos.parametros["forzar"]
    assert interpretar_umbrales(["80", "90", "95", "sshd"]).servicios_criticos == ["sshd"]
    with pytest.raises(ValidationError):
        interpretar_umbrales(["101", "90", "95"])


def test_contexto_de_agentes_solo_referencia_archivo_de_credenciales(tmp_path):
    ruta = tmp_path / "privado.json"
    ruta.write_text('{"contrasena":"no-mostrar-esta-clave"}')
    cfg = Configuracion(
        _env_file=None,
        nombre_base_datos="pruebas",
        usuario_base_datos="pruebas",
        contrasena_base_datos="pruebas",
        archivo_cliente_ia=ruta,
    )
    contexto = IALocal(cfg).contexto_herramientas()
    assert "aplicacion.comandos.hermes" in contexto and str(ruta) in contexto
    assert "no-mostrar-esta-clave" not in contexto


async def test_cliente_envia_autenticacion_y_json_a_un_servidor_local():
    from aiohttp import web

    recibidos = []

    async def accion(solicitud):
        recibidos.append((solicitud.headers.get("Authorization"), await solicitud.json()))
        return web.json_response({"estado": "completada"})

    aplicacion = web.Application()
    aplicacion.router.add_post("/api/v1/prueba", accion)
    ejecutor = web.AppRunner(aplicacion)
    await ejecutor.setup()
    sitio = web.TCPSite(ejecutor, "127.0.0.1", 0)
    await sitio.start()
    puerto = sitio._server.sockets[0].getsockname()[1]
    try:
        cfg = ConfiguracionCliente(
            url=f"http://127.0.0.1:{puerto}", usuario="agente", contrasena="clave"
        )
        assert await solicitar_api(cfg, "POST", "/api/v1/prueba", {"dato": 1}) == {
            "estado": "completada"
        }
        assert recibidos == [("Basic YWdlbnRlOmNsYXZl", {"dato": 1})]
    finally:
        await ejecutor.cleanup()
