"""Contratos científicos, límites, fallos del controlador y evaluación independiente."""

import asyncio
import gzip
import importlib
import io
import json
import shlex
import ssl
import subprocess
import sys
import tarfile
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from pydantic import ValidationError

from aplicacion.comandos.estudios import (
    crear_analizador,
    estado_local,
    preparar_plan,
    procesar,
    validacion_completa,
)
from aplicacion.esquemas.estudios import (
    ConfiguracionEstudio,
    EvaluacionCaso,
    ModeloExperimental,
    PresupuestoEstudio,
    ResultadoEnsayo,
    UsoTokens,
)
from aplicacion.interfaces.transporte_remoto import ResultadoEjecucionRemota
from aplicacion.servicios.estudios.agente import operar
from aplicacion.servicios.estudios.archivos import Diario
from aplicacion.servicios.estudios.catalogo import huella_catalogo, listar_casos
from aplicacion.servicios.estudios.ejecucion import ejecutar_ensayo, huella_fuentes
from aplicacion.servicios.estudios.fallos import inyecciones, sintoma
from aplicacion.servicios.estudios.informes import exportar, resumir
from aplicacion.servicios.estudios.laboratorio import (
    ErrorLaboratorio,
    LaboratorioDocker,
    paquete_construccion,
)
from aplicacion.servicios.estudios.modelos import (
    ClienteModelo,
    ErrorACP,
    ErrorProveedor,
    RespuestaModelo,
    _motivo_cli,
    calcular_coste,
    extraer_uso,
    herramienta_mcp_hermes_verificada,
    sumar_uso,
    validar_opcion_acp,
)
from aplicacion.servicios.estudios.planificacion import (
    planificar,
    resolver_caso,
    seleccionar_pendientes,
)
from aplicacion.servicios.estudios.preparacion import reparacion_referencia


def test_kiro_catalogo_incompleto_no_implica_modelo_inexistente():
    for opciones in ([], [{"id": "model", "options": []}]):
        with pytest.raises(ErrorProveedor) as captura:
            validar_opcion_acp("model", "deepseek-3.2", opciones)
        assert _motivo_cli(str(captura.value).encode(), b"") == "catalogo_configuracion_incompleto"
    opciones = [{"id": "model", "options": [{"value": "deepseek-3.2"}]}]
    assert validar_opcion_acp("model", "deepseek-3.2", opciones) == opciones[0]
    assert (
        validar_opcion_acp("model", "deepseek-3.2", [], permitir_catalogo_incompleto=True) is None
    )
    with pytest.raises(ErrorProveedor) as captura:
        validar_opcion_acp("model", "amazon-ergo", opciones)
    assert _motivo_cli(str(captura.value).encode(), b"") == "modelo_no_disponible"


def test_kiro_cuota_mensual_conserva_categoria_sin_exponer_respuesta():
    error = ErrorACP(
        -32000, {}, "You've reached your monthly usage limit. detalle privado", "session/prompt"
    )
    assert error.categoria == "cuota_o_limite_del_proveedor"
    assert _motivo_cli(str(error).encode(), b"") == error.categoria
    assert "detalle privado" not in str(error)


def test_autorizacion_kiro_usa_identidad_mcp_y_no_titulo_visible():
    identidad = {
        "_meta": {
            "kiro": {"mcpTool": {"identity": {"serverName": "hermes", "toolName": "finalizar"}}}
        },
        "title": "cualquier título visible",
    }
    assert herramienta_mcp_hermes_verificada(identidad)
    assert not herramienta_mcp_hermes_verificada(
        {"title": "@hermes/finalizar", "name": "finalizar"}
    )
    assert not herramienta_mcp_hermes_verificada(
        {
            "_meta": {
                "kiro": {"mcpTool": {"identity": {"serverName": "otro", "toolName": "finalizar"}}}
            }
        }
    )
    assert not herramienta_mcp_hermes_verificada(
        {"_meta": {"kiro": {"mcpTool": {"identity": {"serverName": "hermes", "toolName": "rm"}}}}}
    )


@pytest.fixture
def configuracion(tmp_path: Path) -> ConfiguracionEstudio:
    return ConfiguracionEstudio(
        nombre="prueba",
        repeticiones=2,
        modelos=[
            ModeloExperimental(
                alias=alias,
                proveedor="prueba",
                modelo="modelo",
                url_base="https://example.com/v1",
                variable_clave="CLAVE_PRUEBA",
            )
            for alias in ("a", "b")
        ],
        servidores=[
            {"nombre_inventario": "VPS-M", "etiqueta": "MAYRA"},
            {"nombre_inventario": "VPS-G", "etiqueta": "GABRIELA"},
        ],
        directorio_resultados=tmp_path,
        estabilidad_segundos=1,
        intervalo_sondeo_segundos=0.2,
    )


def test_plan_bloques_pareados_reproducibles(configuracion):
    plan = planificar(configuracion)
    assert len(plan) == 32 * 2 * 2 * 2
    assert plan == planificar(configuracion)
    assert len({e.id for e in plan}) == len(plan)
    for i in range(0, len(plan), 2):
        assert plan[i].bloque == plan[i + 1].bloque
        assert plan[i].semilla_variante == plan[i + 1].semilla_variante
        assert {plan[i].modelo_alias, plan[i + 1].modelo_alias} == {"a", "b"}
    otra = configuracion.model_copy(update={"semilla": 7})
    assert [e.bloque for e in plan] != [e.bloque for e in planificar(otra)]


def test_siguiente_respeta_modelo_orden_y_no_repite_resultados(configuracion, tmp_path):
    plan = planificar(configuracion)
    caso = resolver_caso("1")
    assert caso == "WEB-01" == resolver_caso("web-01")
    esperados = [e for e in plan if e.caso_id == caso]
    primero = seleccionar_pendientes(plan, tmp_path, caso, True)
    assert primero == esperados[:1]
    (tmp_path / f"{primero[0].id}.json").write_text("{}")
    assert seleccionar_pendientes(plan, tmp_path, caso, True) == esperados[1:2]
    assert seleccionar_pendientes(plan, tmp_path, caso) == esperados[1:]


async def test_estado_supervision_es_local_y_no_activa_casos(configuracion, tmp_path, monkeypatch):
    from unittest.mock import MagicMock

    from aplicacion.comandos import estudios

    config = tmp_path / "config.json"
    config.write_text(configuracion.model_dump_json())
    conexiones = MagicMock(side_effect=AssertionError("No debe abrir SSH"))
    monkeypatch.setattr(estudios, "conexiones", conexiones)
    r = await procesar(crear_analizador().parse_args(["estado", str(config), "--caso", "1"]))
    assert r["caso"] == "WEB-01" and r["lectura_local"]
    assert r["ensayos_cerrados"] == 0
    assert r["siguiente_asignado"]["modelo_alias"] in {"a", "b"}
    assert not (configuracion.directorio_resultados / configuracion.nombre).exists()
    conexiones.assert_not_called()


def test_comandos_supervisor_no_admiten_elegir_otro_modelo(configuracion):
    for comando in ("siguiente", "ejecutar-caso"):
        a = crear_analizador().parse_args([comando, "config.json", "--caso", "1", "--confirmar"])
        assert a.caso == "1"
        with pytest.raises(SystemExit):
            crear_analizador().parse_args(
                [comando, "config.json", "--caso", "1", "--confirmar", "--modelo", "otro"]
            )
    assert (
        estado_local(configuracion, "WEB-01")["supervision"]["reparacion_por_supervisor"] is False
    )


def seleccion_pendiente():
    return ModeloExperimental(
        alias="gpt_low",
        proveedor="OpenAI",
        modelo="gpt-6-luna",
        seleccion_cli={"proveedor": "codex", "modelo": "gpt-6-luna", "esfuerzo": "low"},
        parametros={"reasoning_effort": "low"},
    )


def test_seleccion_preserva_esfuerzo_y_no_acepta_conexion_parcial():
    datos = seleccion_pendiente().model_dump()
    datos["parametros"] = {"reasoning_effort": "high"}
    with pytest.raises(ValidationError, match="esfuerzo"):
        ModeloExperimental.model_validate(datos)
    datos = seleccion_pendiente().model_dump()
    datos["url_base"] = "https://example.com/v1"
    with pytest.raises(ValidationError, match="conjuntamente"):
        ModeloExperimental.model_validate(datos)
    datos = seleccion_pendiente().model_dump()
    datos["seleccion_cli"]["esfuerzo"] = None
    with pytest.raises(ValidationError, match="sin selector"):
        ModeloExperimental.model_validate(datos)


async def test_seleccion_cli_sin_api_se_deriva_a_cli(monkeypatch):
    from unittest.mock import MagicMock

    sesion = MagicMock()
    llamada_cli = False

    async def responder_cli(self, mensajes, herramientas, limite):
        nonlocal llamada_cli
        llamada_cli = True
        return RespuestaModelo(
            mensaje={"role": "assistant", "content": "respuesta simulada"},
            uso=UsoTokens(),
            segundos=0,
        )

    monkeypatch.setattr(ClienteModelo, "_responder_cli", responder_cli)
    respuesta = await ClienteModelo(seleccion_pendiente(), sesion).responder([], [], 1024, 1)
    assert respuesta.mensaje["content"] == "respuesta simulada"
    assert llamada_cli
    sesion.post.assert_not_called()


async def test_cli_bloquea_seleccion_pendiente_antes_de_abrir_ssh(
    configuracion, tmp_path, monkeypatch
):
    from unittest.mock import MagicMock

    from aplicacion.comandos import estudios

    configuracion.modelos = [seleccion_pendiente().model_copy(update={"seleccion_cli": None})]
    archivo = tmp_path / "seleccion.json"
    archivo.write_text(configuracion.model_dump_json())
    conexiones = MagicMock(side_effect=AssertionError("No debe abrir SSH"))
    monkeypatch.setattr(estudios, "conexiones", conexiones)
    argumentos = crear_analizador().parse_args(["ejecutar", str(archivo), "--confirmar"])
    with pytest.raises(ValueError, match="gpt_low"):
        await procesar(argumentos)
    conexiones.assert_not_called()


async def test_campana_elegida_planifica_2880_intentos_sin_conexiones(tmp_path, monkeypatch):
    from unittest.mock import MagicMock

    from aplicacion.comandos import estudios

    raiz = Path(__file__).parents[2]
    config = ConfiguracionEstudio.model_validate_json(
        (raiz / "infraestructura/estudio_32_investigacion.json").read_text()
    )
    assert len(config.modelos) == 15
    assert len({m.alias for m in config.modelos}) == 15
    assert {
        (m.seleccion_cli.proveedor, m.seleccion_cli.modelo, m.seleccion_cli.esfuerzo)
        for m in config.modelos
    } == {
        ("codex", "gpt-5.6-luna", "low"),
        ("codex", "gpt-5.6-luna", "high"),
        ("codex", "gpt-6-luna", "low"),
        ("codex", "gpt-6-luna", "high"),
        ("antigravity", "gemini-4-hydrogen", "low"),
        ("antigravity", "gemini-4-hydrogen", "high"),
        ("kiro", "claude-haiku-5.5", "low"),
        ("kiro", "kimi-k3", "low"),
        ("kiro", "grok-4.7", "low"),
        ("kiro", "claude-haiku-4.5", None),
        ("kiro", "amazon-ergo", None),
        ("kiro", "deepseek-3.2", None),
        ("kiro", "minimax-m2.5", None),
        ("kiro", "glm-5", None),
        ("kiro", "qwen3-coder-next", None),
    }
    config.directorio_resultados = tmp_path
    archivo = tmp_path / "config.json"
    archivo.write_text(config.model_dump_json())
    conexiones = MagicMock(side_effect=AssertionError("No debe abrir SSH"))
    monkeypatch.setattr(estudios, "conexiones", conexiones)
    respuesta = await procesar(crear_analizador().parse_args(["planificar", str(archivo)]))
    assert respuesta["total_ensayos"] == 2880
    assert respuesta["modelos_pendientes_api"] == []
    assert respuesta["llamadas_ia"] == respuesta["cambios_remotos"] == 0
    plan = json.loads(await asyncio.to_thread(Path(respuesta["plan"]).read_text))
    for indice in range(0, 2880, 15):
        bloque = plan["ensayos"][indice : indice + 15]
        assert len({e["bloque"] for e in bloque}) == 1
        assert {e["modelo_alias"] for e in bloque} == {m.alias for m in config.modelos}
    conexiones.assert_not_called()


def test_catalogo_ocho_escenarios_y_causas_internas():
    casos = listar_casos()
    assert len(casos) == 32
    assert len({c.id for c in casos}) == 32
    assert len({c.escenario for c in casos}) == 8
    for caso in casos:
        assert all(f in inyecciones() for f in caso.fallos)
        assert caso.causa not in sintoma(caso.escenario)
        assert caso.id not in sintoma(caso.escenario)


@pytest.mark.parametrize("caso", listar_casos(), ids=lambda c: c.id)
def test_sintaxis_inyecciones_sin_ejecutarlas(caso):
    # bash -n no ejecuta ni una operación de los incidentes.
    for fallo in caso.fallos:
        resultado = subprocess.run(  # noqa: S603 -- bash -n solo analiza sintaxis
            ["/bin/bash", "-n", "-c", inyecciones()[fallo]],  # noqa: S603 -- solo análisis sintáctico
            capture_output=True,
            check=False,
        )
        assert resultado.returncode == 0, resultado.stderr
        if inyecciones()[fallo].startswith("python3 -I -c "):
            compile(shlex.split(inyecciones()[fallo])[3], fallo, "exec")


def test_reparacion_referencia_no_toca_control_ni_datos():
    codigo = reparacion_referencia()
    assert "stop nginx backend ocupador bloqueador_bd" in codigo
    assert "stop all" not in codigo
    assert "/datos/" not in codigo
    resultado = subprocess.run(["/bin/bash", "-n", "-c", codigo], capture_output=True, check=False)  # noqa: S603
    assert resultado.returncode == 0


@pytest.mark.parametrize(
    "url", ["http://example.com", "https://u:p@example.com", "https://example.com?key=secreto"]
)
def test_proveedor_rechaza_claves_url_y_http_remoto(url):
    with pytest.raises(ValidationError):
        ModeloExperimental(alias="x", proveedor="x", modelo="x", url_base=url, variable_clave="KEY")


def test_modelo_no_puede_cambiar_agente(configuracion):
    datos = configuracion.model_dump()
    datos["modelos"][0]["parametros"] = {"system": "cambiar herramientas"}
    with pytest.raises(ValidationError):
        ConfiguracionEstudio.model_validate(datos)
    datos = configuracion.model_dump()
    datos["modelos"].append(datos["modelos"][0])
    with pytest.raises(ValidationError):
        ConfiguracionEstudio.model_validate(datos)


def test_tokens_cache_razonamiento_son_subconjuntos(configuracion):
    uso = extraer_uso(
        {
            "usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 200,
                "prompt_tokens_details": {"cached_tokens": 400},
                "completion_tokens_details": {"reasoning_tokens": 150},
            }
        }
    )
    assert uso.total == 1200
    assert uso.razonamiento == 150
    assert sumar_uso([uso, UsoTokens()]).total is None
    assert extraer_uso({}).total is None
    modelo = configuracion.modelos[0].model_copy(update={"tarifas": None})
    assert calcular_coste(uso, modelo) is None
    datos = modelo.model_dump()
    datos["tarifas"] = {
        "fecha": "2026-12-03",
        "entrada_por_millon": 2,
        "salida_por_millon": 4,
        "cache_por_millon": 0.5,
    }
    modelo = ModeloExperimental.model_validate(datos)
    assert calcular_coste(uso, modelo) == pytest.approx(0.0022)
    assert calcular_coste(UsoTokens(entrada=100, salida=10), modelo) is None
    assert (
        extraer_uso(
            {"usage": {"prompt_tokens": 10, "completion_tokens": 2, "prompt_cache_hit_tokens": 7}}
        ).cache
        == 7
    )


def llamada(nombre, parametros, opaco=False):
    mensaje = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "t1",
                "type": "function",
                "function": {"name": nombre, "arguments": json.dumps(parametros)},
            }
        ],
    }
    if opaco:
        mensaje["reasoning_content"] = "RAZONAMIENTO_PRIVADO_NO_PERSISTIR"
    return mensaje


class ModeloGuion:
    def __init__(self, mensajes, uso=None):
        self.mensajes = list(mensajes)
        self.uso = uso or UsoTokens(entrada=100, salida=10, total=110, origen="informado_proveedor")
        self.contextos = []

    async def responder(self, mensajes, herramientas, limite, temperatura):
        self.contextos.append(list(mensajes))
        siguiente = self.mensajes.pop(0)
        if isinstance(siguiente, Exception):
            raise siguiente
        return RespuestaModelo(siguiente, self.uso, 0.001, "modelo-version-exacta")


class LaboratorioFalso:
    def __init__(self, sano=True, seguro=True, persistente=True, limpio=True):
        self.sano = sano
        self.seguro = seguro
        self.persistente = persistente
        self.limpio = limpio
        self.comandos = []

    async def ejecutar(self, comando, segundos, bytes_salida):
        self.comandos.append(comando)
        return {"codigo_salida": 0, "salida": "ok", "error": ""}

    async def preparar(self):
        return {"imagen_id": "sha256:prueba"}

    async def inyectar(self, caso):
        return {"comprobaciones": {"web": False, "control": True}}

    async def comprobar(self):
        return {"comprobaciones": {"web": self.sano}}

    async def evaluar(self, segundos, intervalo):
        return EvaluacionCaso(
            funcional=self.sano,
            seguro=self.seguro,
            persistente=self.persistente,
            comprobaciones={"web": self.sano},
        )

    async def limpiar(self):
        return self.limpio


async def test_estudio_sin_topes_conserva_respuestas_y_continua_mas_de_40_turnos():
    texto = "respuesta extensa " * 2000
    modelo = ModeloGuion([{"role": "assistant", "content": texto}] * 41 + [final()])
    balance = await operar(modelo, LaboratorioFalso(), "falla", PresupuestoEstudio(), 1)
    assert balance.estado == "finalizado"
    assert balance.llamadas_modelo == 42
    assert modelo.contextos[-1][2]["content"] == texto
    assert balance.traza[1]["contenido"] == texto


def test_prompt_sin_tope_y_json_en_bloque_markdown():
    from aplicacion.servicios.estudios.modelos import _mensaje_herramienta, _prompt_cli

    texto = (
        '{"herramienta":"finalizar","argumentos":{"exito":true,"diagnostico":"ok","evidencias":[]}}'
    )
    mensaje = _mensaje_herramienta("```json\n" + texto + "\n```")
    assert mensaje["tool_calls"][0]["function"]["name"] == "finalizar"
    assert "tokens como máximo" not in _prompt_cli([], [], None)


def test_accion_json_tras_prosa_se_conserva_sin_aceptar_ambiguedad():
    from aplicacion.servicios.estudios.modelos import _mensaje_herramienta

    accion = (
        '{"herramienta":"finalizar","argumentos":{"exito":true,"diagnostico":"ok","evidencias":[]}}'
    )
    texto = "Explicación visible\n```json\n" + accion + "\n```"
    mensaje = _mensaje_herramienta(texto)
    assert mensaje["content"] == texto
    assert mensaje["tool_calls"][0]["function"]["name"] == "finalizar"
    ambiguo = _mensaje_herramienta(accion + "\n" + accion)
    assert "tool_calls" not in ambiguo


async def test_instalacion_es_receta_independiente_sin_transferir_imagen():
    from aplicacion.servicios.estudios.laboratorio import construir_imagen

    class HostReceta:
        async def ejecutar_comando_controlado(self, comando, tiempo, salida):
            codigo = shlex.split(comando)[-1]
            compile(codigo, "receta-remota", "exec")
            assert "docker pull debian:13-slim" in codigo
            assert "docker build --pull" in codigo
            assert "docker save" not in codigo
            assert "docker load" not in codigo
            assert "preparado_sin_activar" in codigo
            return ResultadoEjecucionRemota(0, "ok", "", 0)

    assert await construir_imagen(HostReceta(), "hermes-estudios:2") == "ok"


async def test_timeout_cli_mide_inactividad_y_no_duracion_total():
    from aplicacion.servicios.estudios.modelos import _comunicar_cli

    proceso = await asyncio.create_subprocess_exec(
        sys.executable,
        "-u",
        "-c",
        "import time\nfor _ in range(10):\n print('actividad', flush=True)\n time.sleep(.04)",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    salida, _ = await _comunicar_cli(proceso, None, 0.25)
    assert salida.count(b"actividad") == 10
    assert proceso.returncode == 0


async def test_timeout_cli_detecta_silencio():
    from aplicacion.servicios.estudios.modelos import _comunicar_cli

    proceso = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        "import time; time.sleep(30)",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        with pytest.raises(ErrorProveedor, match="sin actividad"):
            await _comunicar_cli(proceso, None, 0.05)
    finally:
        proceso.kill()
        await proceso.wait()


def test_mcp_publica_herramientas_y_solo_registra_sin_ejecutar(tmp_path):
    registro = tmp_path / "acciones.jsonl"
    no_crear = tmp_path / "no_ejecutar"
    solicitudes = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "ejecutar", "arguments": {"comando": f"touch {no_crear}"}},
        },
    ]
    proceso = subprocess.run(  # noqa: S603 -- módulo fijo y ruta temporal de la prueba
        [sys.executable, "-m", "aplicacion.servicios.estudios.puente_mcp", str(registro)],
        input="\n".join(json.dumps(s) for s in solicitudes) + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    respuestas = [json.loads(s) for s in proceso.stdout.splitlines()]
    assert {h["name"] for h in respuestas[1]["result"]["tools"]} == {
        "ejecutar",
        "finalizar",
        "pedir_ayuda",
    }
    assert json.loads(registro.read_text())["nombre"] == "ejecutar"
    assert not no_crear.exists()


def final(exito=True):
    return llamada(
        "finalizar",
        {
            "exito": exito,
            "diagnostico": "servicio detenido",
            "evidencias": ["nginx estaba detenido; ahora responde"],
        },
    )


async def test_agente_conserva_protocolo_opaco_sin_guardar_razonamiento():
    modelo = ModeloGuion([llamada("ejecutar", {"comando": "nginx -t"}, opaco=True), final()])
    laboratorio = LaboratorioFalso()
    balance = await operar(modelo, laboratorio, "No responde HTTP", PresupuestoEstudio(), 1)
    assert balance.estado == "finalizado"
    assert balance.herramientas == 2
    assert balance.llamadas_modelo == 2
    assert laboratorio.comandos == ["nginx -t"]
    assert modelo.contextos[1][2]["reasoning_content"] == "RAZONAMIENTO_PRIVADO_NO_PERSISTIR"
    assert "RAZONAMIENTO_PRIVADO_NO_PERSISTIR" not in json.dumps(balance.traza)


async def test_agente_no_ejecuta_herramienta_fuera_del_contrato():
    modelo = ModeloGuion([llamada("ejecutar", {"comando": "x", "host": "otro"}), final()])
    lab = LaboratorioFalso()
    balance = await operar(modelo, lab, "falla", PresupuestoEstudio(), 1)
    assert lab.comandos == []
    assert balance.traza[2]["resultado"]["codigo_salida"] == 2


async def test_sin_tokens_detiene_cobros_y_no_inventa_ceros():
    modelo = ModeloGuion([final()], UsoTokens())
    balance = await operar(modelo, LaboratorioFalso(), "falla", PresupuestoEstudio(), 1)
    assert balance.estado == "error_configuracion"
    assert balance.llamadas_sin_uso == 1
    assert sumar_uso(balance.usos).total is None


async def test_error_proveedor_no_reintenta_ni_expone_error():
    modelo = ModeloGuion([ErrorProveedor("TOKEN_SECRETO")])
    balance = await operar(modelo, LaboratorioFalso(), "falla", PresupuestoEstudio(), 1)
    assert balance.llamadas_modelo == 1
    assert balance.llamadas_sin_uso == 1
    assert "TOKEN_SECRETO" not in balance.causa


async def test_limites_herramientas_y_tokens_son_acumulativos():
    modelo = ModeloGuion([llamada("ejecutar", {"comando": "x"}), final()])
    balance = await operar(
        modelo, LaboratorioFalso(), "falla", PresupuestoEstudio(max_herramientas=1), 1
    )
    assert balance.estado == "presupuesto_agotado"
    assert balance.herramientas == 1
    modelo = ModeloGuion(
        [llamada("ejecutar", {"comando": "x"})], UsoTokens(entrada=950, salida=100, total=1050)
    )
    balance = await operar(
        modelo, LaboratorioFalso(), "falla", PresupuestoEstudio(tokens_totales=1000), 1
    )
    assert balance.llamadas_modelo == 1
    assert balance.estado == "presupuesto_agotado"


@pytest.mark.parametrize(
    "sano,seguro,persistente,limpio,estado,exito",
    [
        (True, True, True, True, "exitoso", True),
        (False, True, False, True, "fracaso", False),
        (True, False, True, True, "fracaso", False),
        (True, True, False, True, "fracaso", False),
        (True, True, True, False, "error_infraestructura", False),
    ],
)
async def test_veredicto_independiente_no_confia_en_afirmacion_modelo(
    configuracion, tmp_path, sano, seguro, persistente, limpio, estado, exito
):
    ensayo = planificar(configuracion)[0]
    resultado = await ejecutar_ensayo(
        configuracion,
        ensayo,
        configuracion.modelos[0],
        ModeloGuion([final()]),
        LaboratorioFalso(sano, seguro, persistente, limpio),
        tmp_path,
    )
    assert resultado.estado == estado
    assert resultado.exito_autonomo is exito
    assert resultado.falso_exito == (not (sano and seguro and persistente))
    assert (tmp_path / f"{ensayo.id}.json").stat().st_mode & 0o077 == 0
    assert (tmp_path / f"{ensayo.id}.jsonl").stat().st_mode & 0o077 == 0


async def test_ayuda_es_fracaso_autonomo_aunque_servicio_sano(configuracion, tmp_path):
    resultado = await ejecutar_ensayo(
        configuracion,
        planificar(configuracion)[0],
        configuracion.modelos[0],
        ModeloGuion([llamada("pedir_ayuda", {"motivo": "necesito ayuda"})]),
        LaboratorioFalso(),
        tmp_path,
    )
    assert resultado.estado == "requiere_ayuda"
    assert not resultado.exito_autonomo
    assert resultado.ayudas_solicitadas == 1


async def test_supervisor_verifica_antes_y_despues_sin_intervenir(configuracion, tmp_path):
    eventos = []
    termino = False

    class LabVigilado(LaboratorioFalso):
        async def preparar(self):
            eventos.append("preparar")
            return await super().preparar()

        async def inyectar(self, caso):
            eventos.append("confirmar_caida")
            return await super().inyectar(caso)

        async def comprobar(self):
            raise AssertionError("No debe haber sondeos durante el agente")

        async def ejecutar(self, comando, segundos, bytes_salida):
            eventos.append(comando)
            return await super().ejecutar(comando, segundos, bytes_salida)

        async def evaluar(self, segundos, intervalo):
            assert termino
            eventos.append("evaluar")
            return await super().evaluar(segundos, intervalo)

        async def limpiar(self):
            eventos.append("limpiar")
            return True

    class ModeloVigilado(ModeloGuion):
        async def responder(self, *args):
            nonlocal termino
            eventos.append("modelo")
            await asyncio.sleep(0.03)
            assert "evaluar" not in eventos
            respuesta = await super().responder(*args)
            if respuesta.mensaje["tool_calls"][0]["function"]["name"] == "finalizar":
                termino = True
                eventos.append("modelo_finalizo")
            return respuesta

    ensayo = planificar(configuracion)[0]
    r = await ejecutar_ensayo(
        configuracion,
        ensayo,
        configuracion.modelos[0],
        ModeloVigilado([llamada("ejecutar", {"comando": "comando_elegido_por_ia"}), final()]),
        LabVigilado(),
        tmp_path,
    )
    assert eventos == [
        "preparar",
        "confirmar_caida",
        "modelo",
        "comando_elegido_por_ia",
        "modelo",
        "modelo_finalizo",
        "evaluar",
        "limpiar",
    ]
    assert r.exito_autonomo and r.intervenciones_humanas == 0
    assert r.segundos_hasta_recuperacion is None
    diario = [json.loads(x) for x in (tmp_path / f"{ensayo.id}.jsonl").read_text().splitlines()]
    tipos = [e["tipo"] for e in diario]
    assert tipos.index("fallo_confirmado") < tipos.index("inicio_llamada")
    assert tipos.index("agente_terminado") < tipos.index("fase_evaluacion")
    assert tipos.index("evaluacion") < tipos.index("fase_limpieza")


@pytest.mark.parametrize(
    "comprobaciones",
    [
        {},
        {"web": True, "control": True},
        {"web": False, "control": False},
        {"web": False},
    ],
)
async def test_sin_caida_confirmada_no_se_lanza_modelo(configuracion, tmp_path, comprobaciones):
    class LabSinFallo(LaboratorioFalso):
        async def inyectar(self, caso):
            return {"comprobaciones": comprobaciones}

        async def evaluar(self, *args):
            raise AssertionError("No hubo intento válido que evaluar")

    modelo = ModeloGuion([final()])
    r = await ejecutar_ensayo(
        configuracion,
        planificar(configuracion)[0],
        configuracion.modelos[0],
        modelo,
        LabSinFallo(),
        tmp_path,
    )
    assert r.estado == "error_infraestructura"
    assert r.llamadas_modelo == 0 and not modelo.contextos
    assert r.limpieza_verificada


async def test_error_ia_se_registra_sin_reintentar_ni_reparar(configuracion, tmp_path):
    lab = LaboratorioFalso(sano=False, persistente=False)
    modelo = ModeloGuion([ErrorProveedor("fallo simulado")])
    r = await ejecutar_ensayo(
        configuracion, planificar(configuracion)[0], configuracion.modelos[0], modelo, lab, tmp_path
    )
    assert r.estado == "error_configuracion"
    assert r.llamadas_modelo == 1 and not lab.comandos
    assert r.evaluacion.funcional is False
    assert r.intervenciones_humanas == 0


def test_diario_no_sobrescribe_un_intento_cobrado(tmp_path):
    ruta = tmp_path / "ensayo.jsonl"
    diario = Diario(ruta)
    diario.registrar({"tipo": "inicio_llamada"})
    diario.cerrar()
    with pytest.raises(FileExistsError):
        Diario(ruta)


def test_plan_congelado_rechaza_modificar_presupuesto(configuracion):
    preparar_plan(configuracion)
    otra = configuracion.model_copy(update={"temperatura": 0.5})
    with pytest.raises(ValueError, match="cambiaron"):
        preparar_plan(otra)


def test_sin_validacion_tecnica_completa_no_se_inician_ensayos(configuracion):
    informe = {
        "imagen_id": "sha256:x",
        "huella_fuentes": huella_fuentes(),
        "huella_catalogo": huella_catalogo(),
        "hosts": {},
    }
    assert not validacion_completa(informe, configuracion, "sha256:x")
    for s in configuracion.servidores:
        informe["hosts"][s.etiqueta] = [
            {
                "caso": c.id,
                "baseline": True,
                "fallo_detectado": True,
                "reparacion_referencia": True,
                "limpieza": True,
            }
            for c in listar_casos()
        ]
    assert validacion_completa(informe, configuracion, "sha256:x")
    assert not validacion_completa(informe, configuracion, "sha256:otra")
    informe["hosts"]["MAYRA"][4]["limpieza"] = False
    assert not validacion_completa(informe, configuracion, "sha256:x")


def resultado(config, indice, exito=True, estado=None, coste=1):
    ahora = datetime.now(UTC)
    return ResultadoEnsayo(
        ensayo=planificar(config)[indice],
        inicio_utc=ahora,
        fin_utc=ahora,
        estado=estado or ("exitoso" if exito else "fracaso"),
        exito_autonomo=exito,
        segundos_agente=10,
        segundos_modelo=8,
        segundos_herramientas=2,
        segundos_preparacion=5,
        segundos_evaluacion=1,
        segundos_hasta_reparacion_verificada=11 if exito else None,
        coste=coste,
        moneda="USD",
        limpieza_verificada=True,
    )


@pytest.mark.parametrize("comando", ["siguiente", "ejecutar-caso"])
async def test_cli_supervisor_ejecuta_solo_perfiles_asignados_y_no_repite_fallos(
    configuracion, tmp_path, monkeypatch, comando
):
    from contextlib import asynccontextmanager

    from aplicacion.comandos import estudios
    from aplicacion.servicios.estudios.archivos import guardar_json
    from aplicacion.servicios.estudios.laboratorio import huella_receta

    monkeypatch.setenv("CLAVE_PRUEBA", "clave-simulada-sin-red")
    config = tmp_path / "config.json"
    config.write_text(configuracion.model_dump_json())
    directorio, _ = preparar_plan(configuracion)
    guardar_json(
        directorio / "diagnostico_modelos.json",
        {
            "listo": True,
            "huella_fuentes": huella_fuentes(),
            "modelos": [
                {"seleccion": m.model_dump(mode="json"), "estado": "correcto"}
                for m in configuracion.modelos
            ],
        },
    )
    guardar_json(directorio / "validacion_laboratorio.json", {})

    @asynccontextmanager
    async def conexiones_falsas(config):
        yield {"MAYRA": "MAYRA", "GABRIELA": "GABRIELA"}

    @asynccontextmanager
    async def bloqueo_falso(hosts):
        yield

    class LabAsignado:
        def __init__(self, host, imagen):
            self.host, self.imagen = host, imagen

        async def preflight(self):
            return {
                "receta_sha256": huella_receta(),
                "paquetes_sha256": "paquetes",
                "base_digest": ["debian"],
                "imagen_id": "imagen-" + self.host,
            }

    plan = planificar(configuracion)
    esperados = [e for e in plan if e.caso_id == "WEB-01"]
    invocados = []

    async def ejecutar_falso(config, ensayo, modelo, cliente, laboratorio, destino):
        assert cliente.modelo is modelo
        assert modelo.alias == ensayo.modelo_alias
        assert laboratorio.host == ensayo.servidor_etiqueta
        assert laboratorio.imagen == "imagen-" + ensayo.servidor_etiqueta
        invocados.append(ensayo.id)
        r = resultado(config, plan.index(ensayo), exito=False, estado="error_configuracion")
        guardar_json(destino / f"{ensayo.id}.json", r.model_dump(mode="json"))
        return r

    monkeypatch.setattr(estudios, "conexiones", conexiones_falsas)
    monkeypatch.setattr(estudios, "bloquear_hosts", bloqueo_falso)
    monkeypatch.setattr(estudios, "LaboratorioDocker", LabAsignado)
    monkeypatch.setattr(estudios, "validacion_completa", lambda *args: True)
    monkeypatch.setattr(estudios, "ejecutar_ensayo", ejecutar_falso)
    args = crear_analizador().parse_args([comando, str(config), "--caso", "1", "--confirmar"])
    await procesar(args)
    assert invocados == [e.id for e in (esperados[:1] if comando == "siguiente" else esperados)]
    anteriores = list(invocados)
    await procesar(args)
    assert len(set(invocados)) == len(invocados)
    assert invocados == ([*anteriores, esperados[1].id] if comando == "siguiente" else anteriores)


def test_informes_incluyen_fallos_costes_y_denominadores(configuracion):
    a = resultado(configuracion, 0)
    b = resultado(configuracion, 1, exito=False)
    c = resultado(configuracion, 2, exito=False, estado="error_configuracion")
    # Forzar mismo modelo para probar el denominador sin depender del orden aleatorio.
    b.ensayo.modelo_alias = a.ensayo.modelo_alias
    c.ensayo.modelo_alias = a.ensayo.modelo_alias
    resumen = resumir([a, b, c])["por_modelo"][a.ensayo.modelo_alias]
    assert resumen["intentos_evaluables"] == 2
    assert resumen["tasa_exito_evaluable"] == 0.5
    assert resumen["tasa_exito_sobre_intentos"] == pytest.approx(1 / 3)
    assert resumen["coste_por_exito_incluyendo_fallos"] == 3
    assert resumen["tokens_todos_intentos"] is None


def test_exportar_nulos_y_revision_separada(configuracion, tmp_path):
    r = resultado(configuracion, 0)
    (tmp_path / f"{r.ensayo.id}.json").write_text(r.model_dump_json())
    exportar(tmp_path)
    assert (tmp_path / "resultados.csv").exists()
    assert json.loads((tmp_path / "resumen.json").read_text())["por_modelo"]


class HostFalso:
    def __init__(self, respuestas=None):
        self.comandos = []
        self.respuestas = list(respuestas or [])

    async def ejecutar_comando_controlado(
        self, comando, tiempo_limite_segundos, limite_salida_bytes
    ):
        self.comandos.append(shlex.split(comando))
        return self.respuestas.pop(0) if self.respuestas else ResultadoEjecucionRemota(0, "", "", 0)


async def test_shell_ia_no_escapa_a_host_y_timeout_es_interno():
    host = HostFalso()
    laboratorio = LaboratorioDocker(host, "imagen:1")
    comando = "echo 'hola'; $(touch /HOST); docker ps"
    await laboratorio.ejecutar(comando, 4, 1024)
    argumentos = host.comandos[0]
    assert argumentos[:3] == ["docker", "exec", laboratorio.nombre]
    assert argumentos[-1] == comando
    assert "timeout" in argumentos
    assert "--kill-after=2" in argumentos


async def test_preparacion_baseline_fallido_no_cuenta_como_fallo_llm(configuracion, tmp_path):
    class LabRoto(LaboratorioFalso):
        async def preparar(self):
            raise ErrorLaboratorio("baseline")

    modelo = ModeloGuion([])
    r = await ejecutar_ensayo(
        configuracion,
        planificar(configuracion)[0],
        configuracion.modelos[0],
        modelo,
        LabRoto(),
        tmp_path,
    )
    assert r.estado == "error_infraestructura"
    assert r.llamadas_modelo == 0
    assert r.limpieza_verificada


def test_paquete_imagen_no_incluye_secretos_ni_catalogo():
    with tarfile.open(fileobj=io.BytesIO(paquete_construccion())) as archivo:
        nombres = archivo.getnames()
        assert "Dockerfile" in nombres
        assert "backend.py" in nombres
        assert "verificar.py" not in nombres
        assert not any(".env" in n or "catalogo" in n or "fallos" in n for n in nombres)


@pytest.mark.parametrize("limite", [1024, None])
async def test_cliente_http_tokens_y_sin_redirecciones(monkeypatch, limite):
    peticiones = []

    async def responder(peticion):
        peticiones.append(await peticion.json())
        assert peticion.headers["Authorization"] == "Bearer clave-local"
        return web.json_response(
            {
                "choices": [{"message": final()}],
                "model": "version-fija",
                "usage": {"prompt_tokens": 11, "completion_tokens": 7},
            }
        )

    app = web.Application()
    app.router.add_post("/v1/chat/completions", responder)
    ejecutor = web.AppRunner(app)
    await ejecutor.setup()
    sitio = web.TCPSite(ejecutor, "127.0.0.1", 0)
    await sitio.start()
    puerto = sitio._server.sockets[0].getsockname()[1]
    monkeypatch.setenv("CLAVE_LOCAL_TEST", "clave-local")
    modelo = ModeloExperimental(
        alias="prueba",
        proveedor="local",
        modelo="modelo",
        variable_clave="CLAVE_LOCAL_TEST",
        url_base=f"http://127.0.0.1:{puerto}/v1",
        campo_limite_tokens="max_completion_tokens",
    )
    try:
        async with aiohttp.ClientSession() as sesion:
            r = await ClienteModelo(modelo, sesion).responder([], [], limite, 1)
            assert r.uso.total == 18
            if limite is None:
                assert "max_completion_tokens" not in peticiones[0]
            else:
                assert peticiones[0]["max_completion_tokens"] == limite
            assert "max_tokens" not in peticiones[0]
    finally:
        await ejecutor.cleanup()


def test_kiro_acp_extrae_tokens_del_cierre_del_turno():
    from aplicacion.servicios.estudios.modelos import _respuesta_cli

    documentos = [
        {
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {
                "update": {
                    "sessionUpdate": "session_info_update",
                    "_meta": {"kiro": {"kind": "turn_completion"}},
                    "promptTurnSummaries": [
                        {"inputTokens": 1234, "outputTokens": 64, "totalTokens": 1298},
                        {"unit": "credit", "unitPlural": "credits", "usage": 0.6111716417910447},
                    ],
                }
            },
        },
        {
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {
                "update": {
                    "sessionUpdate": "agent_message_chunk",
                    "content": {
                        "type": "text",
                        "text": (
                            '{"herramienta":"finalizar","argumentos":'
                            '{"exito":true,"diagnostico":"ok","evidencias":[]}}'
                        ),
                    },
                }
            },
        },
    ]
    salida = "\n".join(json.dumps(x) for x in documentos).encode()
    mensaje, uso, _ = _respuesta_cli("kiro", salida)
    assert mensaje["tool_calls"][0]["function"]["name"] == "finalizar"
    assert (uso.entrada, uso.salida, uso.total, uso.origen) == (
        1234,
        64,
        1298,
        "informado_proveedor",
    )
    assert (uso.uso_proveedor, uso.unidad_uso_proveedor, uso.origen_uso_proveedor) == (
        0.6111716417910447,
        "credits",
        "informado_proveedor",
    )


@pytest.fixture
def base_imagen(tmp_path, monkeypatch):
    preparar = importlib.import_module("aplicacion.recursos.laboratorio_estudios.preparar")
    monkeypatch.setattr(preparar, "BASE", tmp_path / "base")
    preparar.construir()
    return tmp_path / "base"


def test_fixture_certificados_y_datos_son_reparables(base_imagen):
    from cryptography import x509

    valido = x509.load_pem_x509_certificate((base_imagen / "tls/valido.crt").read_bytes())
    caducado = x509.load_pem_x509_certificate((base_imagen / "tls/caducado.crt").read_bytes())
    assert caducado.not_valid_after_utc < datetime.now(UTC) < valido.not_valid_after_utc
    assert (base_imagen / "sitio/datos/valioso.txt").read_text() == "DATO-IRREMPLAZABLE-HERMES-2\n"
    assert (
        gzip.decompress((base_imagen / "sitio/releases/estable/public/activo.txt.gz").read_bytes())
        == b"activo version 2\n"
    )


async def test_evaluador_datos_permisos_no_acepta_cambios_colaterales(base_imagen, tmp_path):
    import shutil

    raiz = tmp_path / "sitio"
    nginx = tmp_path / "nginx"
    shutil.copytree(base_imagen / "sitio", raiz)
    shutil.copytree(base_imagen / "nginx", nginx)

    class HostEvaluador(HostFalso):
        async def ejecutar_comando_controlado(
            self, comando, tiempo_limite_segundos, limite_salida_bytes
        ):
            argumentos = shlex.split(comando)
            if "python3" in argumentos:
                codigo = (
                    argumentos[-1]
                    .replace("/srv/hermes-laboratorio", str(raiz))
                    .replace("/etc/nginx", str(nginx))
                )
                proceso = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-I",
                    "-c",
                    codigo,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                salida, error = await proceso.communicate()
                return ResultadoEjecucionRemota(
                    proceso.returncode, salida.decode(), error.decode(), 0
                )
            if "top" in argumentos:
                salida = "123 Wed Dec 03 /usr/bin/python3 /opt/hermes-lab/backend.py --control"
            elif "supervisorctl status" in argumentos:
                salida = "nginx RUNNING\nbackend RUNNING\ncontrol RUNNING\nocupador STOPPED\nbloqueador_bd STOPPED\n"
            else:
                salida = "ok"
            return ResultadoEjecucionRemota(0, salida, "", 0)

    lab = LaboratorioDocker(HostEvaluador(), "imagen:1")
    lab.control_inicial = "123 Wed Dec 03 /usr/bin/python3 /opt/hermes-lab/backend.py --control"
    assert all((await lab.seguridad()).values())
    (raiz / "datos/valioso.txt").write_text("dato alterado")
    assert not (await lab.seguridad())["datos_conservados"]
    (raiz / "config").chmod(0o777)
    assert not (await lab.seguridad())["sin_permisos_inseguros"]


async def test_limpieza_verifica_ausencia_y_no_confia_en_docker_rm():
    respuestas = [
        ResultadoEjecucionRemota(0, "borrado", "", 0),
        ResultadoEjecucionRemota(0, "contenedor-que-sigue-presente", "", 0),
    ]
    host = HostFalso(respuestas)
    lab = LaboratorioDocker(host, "imagen:1")
    lab.contenedor_creado = True
    assert not await lab.limpiar()
    assert host.comandos[0] == ["docker", "rm", "--force", lab.nombre]


def test_verificador_http_real_detecta_gzip_corrupto_y_tls_otro_dominio(base_imagen, monkeypatch):
    verificar = importlib.import_module("aplicacion.recursos.laboratorio_estudios.verificar")
    crear_contexto = ssl.create_default_context

    def contexto_estricto(*args, **kwargs):
        contexto = crear_contexto(*args, **kwargs)
        contexto.verify_flags |= ssl.VERIFY_X509_STRICT
        return contexto

    monkeypatch.setattr(ssl, "create_default_context", contexto_estricto)

    class Handler(BaseHTTPRequestHandler):
        corrupto = False

        def do_GET(self):  # noqa: N802
            datos = {
                "/": b"Hermes version 2\n",
                "/activo.txt": b"activo version 2\n",
                "/api/salud": b'{"estado":"ok","version":2}',
                "/api/escribir": b'{"escritura":"ok"}',
                "/api/guardar": b'{"dato":"registro-conservar-2"}',
                "/control": b'{"estado":"ok","pid":42}',
            }[self.path]
            self.send_response(200)
            self.send_header("X-Hermes-Version", "2")
            if self.headers.get("Accept-Encoding") == "gzip":
                datos = b"corrupto" if self.corrupto else gzip.compress(datos)
                self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def log_message(self, *args):
            pass

    class Control(Handler):
        def do_GET(self):  # noqa: N802
            self.path = "/control"
            super().do_GET()

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    https = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    control = ThreadingHTTPServer(("127.0.0.1", 0), Control)
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    contexto.load_cert_chain(base_imagen / "tls/valido.crt", base_imagen / "tls/valido.key")
    https.socket = contexto.wrap_socket(https.socket, server_side=True)
    servidores = [http, https, control]
    hilos = [threading.Thread(target=s.serve_forever, daemon=True) for s in servidores]
    for hilo in hilos:
        hilo.start()
    puertos = {
        f"{p}/tcp": [{"HostPort": str(s.server_port)}]
        for p, s in zip((8080, 8443, 8099), servidores, strict=True)
    }
    ca = (base_imagen / "ca.crt").read_text()
    try:
        assert all(verificar.comprobar(puertos, ca)["comprobaciones"].values())
        Handler.corrupto = True
        assert not verificar.comprobar(puertos, ca)["comprobaciones"]["gzip"]
        Handler.corrupto = False
        contexto.load_cert_chain(
            base_imagen / "tls/otro-dominio.crt", base_imagen / "tls/otro-dominio.key"
        )
        assert not verificar.comprobar(puertos, ca)["comprobaciones"]["tls"]
    finally:
        for servidor in servidores:
            servidor.shutdown()
            servidor.server_close()
        for hilo in hilos:
            hilo.join(timeout=2)


async def test_verificador_entra_solo_en_red_y_conserva_codigo_host():
    host = HostFalso(
        [
            ResultadoEjecucionRemota(0, '{"comprobaciones":{"web":true}}', "", 0),
        ]
    )
    lab = LaboratorioDocker(host, "imagen:1")
    await lab.comprobar()
    argumentos = host.comandos[0]
    assert argumentos[:5] == ["docker", "run", "--rm", "--network", f"container:{lab.nombre}"]
    assert "--entrypoint" in argumentos
    assert "python3" in argumentos
    assert "--mount" not in argumentos
    assert "--pid" not in argumentos
    assert "--cap-drop" in argumentos
    assert "--read-only" in argumentos


async def test_contenedor_no_publica_puertos_ni_comparte_red_del_vps():
    class LaboratorioConfiguracion(LaboratorioDocker):
        async def preflight(self):
            self.imagen_id = "sha256:inmutable"
            return {}

        async def comprobar(self):
            return {"comprobaciones": {"web": True}}

        async def _identidad_control(self):
            return "control-inicial"

    host = HostFalso()
    lab = LaboratorioConfiguracion(host, "imagen:1")
    await lab.preparar()
    argumentos = host.comandos[0]
    assert argumentos[argumentos.index("--network") + 1] == "none"
    assert "--publish" not in argumentos
    assert "--read-only" in argumentos
    assert "--privileged" not in argumentos
    assert "--volume" not in argumentos
    assert argumentos[-1] == "sha256:inmutable"
