"""Capacidades de tarea, revocación, prompt nativo y SSH explícito."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from aplicacion.acciones.errores import ErrorParametrosAccion
from aplicacion.acciones.registro import CodigoAccion, obtener_definicion_accion
from aplicacion.adaptadores.linux import AdaptadorLinux
from aplicacion.comandos.hermes import crear_analizador, preparar_peticion
from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorPermisoDenegado
from aplicacion.esquemas.acciones import SeleccionServidores
from aplicacion.interfaces.transporte_remoto import ResultadoEjecucionRemota
from aplicacion.modelos.enumeraciones import TipoCredencialConexion
from aplicacion.servicios.cliente_api import ErrorClienteHermes
from aplicacion.servicios.cliente_sesion_ia import solicitar_sesion
from aplicacion.servicios.instrucciones_ia import (
    construir_instrucciones_sistema,
    preparar_espacio_agente,
)
from aplicacion.servicios.sesion_ia import SesionHerramientasIA


@pytest.fixture
def escenario():
    configuracion = Configuracion(
        _env_file=None,
        nombre_base_datos="pruebas",
        usuario_base_datos="pruebas",
        contrasena_base_datos="pruebas",
    )
    transporte = SimpleNamespace(
        ejecutar_comando_controlado=AsyncMock(
            return_value=ResultadoEjecucionRemota(0, "ok", "", 0.1)
        ),
        cerrar=AsyncMock(),
    )
    gestor = SimpleNamespace(
        registrar_ia=AsyncMock(),
        _fabrica_sesiones=Mock(),
        _fabrica_transporte=Mock(return_value=transporte),
    )
    return configuracion, gestor, transporte


async def test_sesion_es_privada_y_deja_de_existir_al_finalizar(escenario):
    cfg, gestor, _ = escenario
    async with SesionHerramientasIA(gestor, cfg, (1, 2, "admin")) as sesion:
        archivo = sesion.archivo
        assert archivo.stat().st_mode & 0o777 == 0o600
        estado = await solicitar_sesion(archivo, "GET", "/api/v1/ia/estado")
        assert estado["transporte"] == "ssh"
        gestor.registrar_ia.assert_awaited_once()
    assert not archivo.exists()
    with pytest.raises(ErrorClienteHermes, match="sesión"):
        await solicitar_sesion(archivo, "GET", "/api/v1/ia/estado")


async def test_token_incorrecto_no_reautoriza_ni_ejecuta(escenario):
    cfg, gestor, _ = escenario
    async with SesionHerramientasIA(gestor, cfg, (1, 2, "admin")) as sesion:
        datos = json.loads(sesion.archivo.read_text())
        datos["token"] = "0" * 64
        sesion.archivo.write_text(json.dumps(datos))
        with pytest.raises(ErrorClienteHermes):
            await solicitar_sesion(sesion.archivo, "GET", "/api/v1/ia/estado")
        gestor.registrar_ia.assert_not_awaited()
        gestor._fabrica_transporte.assert_not_called()


async def test_revocar_autorizacion_invalida_herramientas_antes_de_ssh(escenario):
    cfg, gestor, _ = escenario
    async with SesionHerramientasIA(gestor, cfg, (1, 2, "admin")) as sesion:
        await solicitar_sesion(sesion.archivo, "GET", "/api/v1/ia/estado")
        gestor.registrar_ia.side_effect = ErrorPermisoDenegado("administrador_ia")
        with pytest.raises(ErrorClienteHermes) as error:
            await solicitar_sesion(
                sesion.archivo, "POST", "/api/v1/servidores/1/acciones/obtener_capacidad", {}
            )
        assert error.value.codigo == "permiso_denegado"
        gestor._fabrica_transporte.assert_not_called()


async def test_limite_de_llamadas_se_aplica_sin_reabrir_capacidades(escenario):
    cfg, gestor, _ = escenario
    cfg.max_herramientas_ia_por_tarea = 1
    async with SesionHerramientasIA(gestor, cfg, (1, 2, "admin")) as sesion:
        await solicitar_sesion(sesion.archivo, "GET", "/api/v1/ia/estado")
        with pytest.raises(ErrorClienteHermes):
            await solicitar_sesion(sesion.archivo, "GET", "/api/v1/ia/estado")
        assert gestor.registrar_ia.await_count == 1


async def test_conexion_se_reutiliza_y_se_cierra_una_vez_por_tarea(escenario):
    cfg, gestor, transporte = escenario
    servidor = SimpleNamespace(
        id_servidor=1,
        direccion="127.0.0.1",
        puerto_ssh=22,
        usuario_conexion="operador",
        tipo_credencial=TipoCredencialConexion.CLAVE_SSH,
        referencia_credencial="archivo:prueba",
        huella_clave_host="SHA256:prueba",
    )
    async with SesionHerramientasIA(gestor, cfg, (1, 2, "admin")) as sesion:
        primero = sesion._transporte(servidor)
        await primero.ejecutar_comando_controlado("id", 10, 1024)
        await primero.cerrar()
        transporte.cerrar.assert_not_awaited()
        segundo = sesion._transporte(servidor)
        assert segundo is primero
        await segundo.ejecutar_comando_controlado("uname", 10, 1024)
        assert sesion.metricas["operaciones_ssh"] == 2
        gestor._fabrica_transporte.assert_called_once()
    transporte.cerrar.assert_awaited_once()


def test_prompt_define_transporte_destino_eficiencia_y_verificacion(tmp_path):
    instrucciones = construir_instrucciones_sistema(
        tmp_path / "sesion.json", SeleccionServidores(ids_servidores=[896])
    )
    assert "--sesion" in instrucciones and "896" in instrucciones
    assert "controlador" in instrucciones and "verifica" in instrucciones.lower()
    assert "No" in instrucciones and "registros" in instrucciones
    assert "{{" not in instrucciones
    preparar_espacio_agente(tmp_path, instrucciones)
    assert (tmp_path / "AGENTS.md").read_text() == instrucciones
    agente = json.loads((tmp_path / ".kiro/agents/hermes-operador.json").read_text())
    assert agente["prompt"] == instrucciones and agente["includeMcpJson"] is False


def test_ssh_cli_exige_confirmacion_y_preserva_script_literal():
    parser = crear_analizador()
    with pytest.raises(ErrorClienteHermes):
        preparar_peticion(parser.parse_args(["ssh", "--servidor", "896", "--comando", "uptime"]))
    script = "printf '%s' 'texto con $ y comillas'; exit 7"
    metodo, ruta, datos = preparar_peticion(
        parser.parse_args(["ssh", "--servidor", "896", "--comando", script, "--confirmar"])
    )
    assert metodo == "POST" and ruta.endswith("/896/acciones/ejecutar_comando_ssh")
    assert datos["parametros"]["comando"] == script
    assert datos["confirmar"] is True


@pytest.mark.parametrize(
    "parametros",
    [
        {"comando": " "},
        {"comando": "echo\x00x"},
        {"comando": "id", "tiempo_limite_segundos": 301},
        {"comando": "id", "host": "otro"},
    ],
)
def test_ssh_rechaza_campos_ajenos_y_limites_invalidos(parametros):
    with pytest.raises(ErrorParametrosAccion):
        obtener_definicion_accion("ejecutar_comando_ssh").validar_parametros(parametros)


def test_salida_ssh_fallida_conserva_codigo_y_no_se_convierte_en_exito():
    resultado = AdaptadorLinux().interpretar_accion(
        CodigoAccion.EJECUTAR_COMANDO_SSH, ResultadoEjecucionRemota(7, "diagnóstico", "falló", 0.1)
    )
    assert resultado == {
        "exito": False,
        "codigo_salida": 7,
        "salida": "diagnóstico",
        "error": "falló",
    }
