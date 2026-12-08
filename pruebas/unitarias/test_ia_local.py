"""Contratos de los CLI y del selector de proveedores, sin consumir cuota de IA."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from aplicacion.configuracion import Configuracion
from aplicacion.interfaces.telegram.ia import CLAVE_IA, CLAVE_MENU_IA, InterfazIATelegram
from aplicacion.servicios.ia_local import IALocal
from aplicacion.servicios.tipos_ia import ErrorIALocal, ModeloIA


@pytest.fixture
def configuracion_cli(tmp_path: Path) -> Configuracion:
    codigo = """#!/usr/bin/python3
import json, os, pathlib, sys, time
args = sys.argv[1:]
agy = pathlib.Path(sys.argv[0]).name == "agy-pruebas"
if args == ["models"]:
    print("Consultando modelos...")
    print("modelo-agy-high\\tModelo AGY (High)")
    print("modelo-agy-low\\tModelo AGY (Low)")
    print("modelo-fijo\\tModelo fijo")
    print("--invalido\\tNo usar")
    sys.exit(0)
if args[:1] == ["acp"]:
    assert args == ["acp", "--agent-engine", "v3"]
    for line in sys.stdin:
        req = json.loads(line)
        if req["method"] == "initialize":
            result = {"protocolVersion": 1, "agentCapabilities": {}}
        else:
            assert req["method"] == "session/new"
            assert req["params"]["cwd"] == os.getcwd()
            result = {"sessionId": "sesion-pruebas", "configOptions": [{
                "id": "model", "category": "model", "options": [
                    {"value": "modelo-kiro", "name": "Modelo Kiro", "_meta": {"kiro": {
                        "hasEffort": True, "effortLevels": ["low", "high"]}}},
                    {"value": "modelo-fijo", "name": "Modelo fijo", "_meta": {"kiro": {
                        "hasEffort": False}}},
                    {"value": "solo-default", "name": "Solo default", "_meta": {"kiro": {
                        "hasEffort": True, "effortLevels": ["default"]}}}
                ]}]}
        print(json.dumps({"jsonrpc":"2.0", "id":req["id"], "result": result}), flush=True)
    sys.exit(0)
entrada = sys.stdin.read()
prompt = json.loads(entrada)["message"]["content"] if agy else entrada
if prompt == "esperar":
    pathlib.Path("iniciada").write_text(str(os.getpid()))
    time.sleep(60)
if prompt == "fallar":
    print("secreto de stderr", file=sys.stderr)
    print("secreto de stdout")
    sys.exit(2)
if prompt == "salida-grande":
    print("x" * 2_000_001)
    sys.exit(0)
texto = json.dumps({"argumentos": args, "prompt": prompt, "cwd": os.getcwd(),
    "hermes_en_entorno": any(k.startswith("HERMES_") for k in os.environ)})
if prompt == "larga": texto = "á" * 40_000
if agy:
    print(json.dumps({"event":"step_update", "step_update":{"secreto":"no mostrar"}}))
    result = {"status":"ERROR" if prompt == "error-json" else "SUCCESS", "response":texto}
    print(json.dumps({"event":"result", "result":result}))
else:
    print(json.dumps({"type":"sessionUpdate", "data":{"secreto":"no mostrar"}}))
    print(json.dumps({"type":"runFinished", "data":{
        "status":"error" if prompt == "error-json" else "success",
        "stopReason":"end_turn", "finalText": texto}}))
"""
    for nombre in ("agy-pruebas", "kiro-pruebas"):
        ejecutable = tmp_path / nombre
        ejecutable.write_text(codigo, encoding="utf-8")
        ejecutable.chmod(0o700)
    return Configuracion(
        _env_file=None,
        nombre_base_datos="hermes_pruebas",
        usuario_base_datos="pruebas",
        contrasena_base_datos="pruebas",
        ia_habilitada=True,
        ejecutable_antigravity=str(tmp_path / "agy-pruebas"),
        ejecutable_kiro=str(tmp_path / "kiro-pruebas"),
        directorio_trabajo_ia=tmp_path,
    )


async def test_agy_agrupa_variantes_y_kiro_anuncia_esfuerzos_por_modelo(configuracion_cli):
    ia = IALocal(configuracion_cli)
    agy = await ia.listar_modelos("antigravity")
    assert [(m.identificador, m.nombre, m.esfuerzos) for m in agy] == [
        ("modelo-agy", "Modelo AGY", ("low", "high")),
        ("modelo-fijo", "Modelo fijo", ()),
    ]
    kiro = await ia.listar_modelos("kiro")
    assert [m.esfuerzos for m in kiro] == [("low", "high"), (), ()]
    assert all(m.proveedor == "kiro" for m in kiro)


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
async def test_ejecuta_modelo_esfuerzo_stdin_y_directorio_sin_diagnosticos(
    configuracion_cli, proveedor, monkeypatch
):
    monkeypatch.setenv("HERMES_TOKEN_TELEGRAM", "no heredar")
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[0]
    prompt = "--model intruso; $(touch NO_CREAR) `touch TAMPOCO`\nsegunda línea"
    respuesta = json.loads(await ia.ejecutar(modelo, "low", prompt))
    args = respuesta["argumentos"]
    assert args[args.index("--model") + 1] == (
        "modelo-agy-low" if proveedor == "antigravity" else "modelo-kiro"
    )
    assert args[args.index("--effort") + 1] == "low"
    assert prompt not in args
    assert respuesta["prompt"] == prompt
    assert respuesta["cwd"] == str(configuracion_cli.directorio_trabajo_ia)
    assert not respuesta["hermes_en_entorno"]
    assert not (configuracion_cli.directorio_trabajo_ia / "NO_CREAR").exists()
    assert not ia.ocupado


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
async def test_modelo_sin_esfuerzo_no_envia_bandera(configuracion_cli, proveedor):
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[1]
    respuesta = json.loads(await ia.ejecutar(modelo, "", "consulta"))
    assert "--effort" not in respuesta["argumentos"]
    with pytest.raises(ErrorIALocal, match="esfuerzo"):
        await ia.ejecutar(modelo, "high", "consulta")


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
@pytest.mark.parametrize("prompt", ["fallar", "error-json", "salida-grande"])
async def test_no_expone_salidas_internas_ante_fallos(configuracion_cli, proveedor, prompt):
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[0]
    with pytest.raises(ErrorIALocal) as error:
        await ia.ejecutar(modelo, "low", prompt)
    assert "secreto" not in str(error.value)
    assert not ia.ocupado


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
async def test_limita_respuesta_a_64_kib(configuracion_cli, proveedor):
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[0]
    respuesta = await ia.ejecutar(modelo, "low", "larga")
    assert respuesta.endswith("[Respuesta recortada a 64 KiB.]")
    assert respuesta.startswith("á" * 32_768)


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
async def test_cancelar_termina_proceso_y_bloquea_otro_cli(configuracion_cli, proveedor):
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[0]
    tarea = asyncio.create_task(ia.ejecutar(modelo, "low", "esperar"))
    ruta_pid = configuracion_cli.directorio_trabajo_ia / "iniciada"
    try:
        for _ in range(100):
            if ruta_pid.exists():
                break
            await asyncio.sleep(0.01)
        assert ruta_pid.exists()
        pid = int(ruta_pid.read_text())
        with pytest.raises(ErrorIALocal, match="Ya hay una tarea"):
            await ia.ejecutar(ModeloIA("modelo", "Otro CLI", ("low",)), "low", "consulta")
    finally:
        tarea.cancel()
        with pytest.raises(asyncio.CancelledError):
            await tarea
    assert not await asyncio.to_thread(Path(f"/proc/{pid}").exists)
    assert not ia.ocupado


@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
async def test_plazo_libera_ocupacion(configuracion_cli, proveedor):
    ia = IALocal(configuracion_cli)
    modelo = (await ia.listar_modelos(proveedor))[0]
    configuracion_cli.tiempo_limite_ia_segundos = 0.1
    with pytest.raises(ErrorIALocal, match="tiempo límite"):
        await ia.ejecutar(modelo, "low", "esperar")
    assert not ia.ocupado


@pytest.mark.parametrize("salida", [b"null", b"[]", b"{}", b"secreto interno", b"42"])
@pytest.mark.parametrize("proveedor", ["antigravity", "kiro"])
def test_respuestas_incompatibles_son_errores_comunicables(proveedor, salida):
    with pytest.raises(ErrorIALocal):
        IALocal._respuesta(proveedor, salida)


async def test_binarios_ausentes_y_proveedor_desconocido(configuracion_cli):
    configuracion_cli.ejecutable_kiro = "/no-existe/kiro"
    configuracion_cli.ejecutable_antigravity = "/no-existe/agy"
    ia = IALocal(configuracion_cli)
    for proveedor in ("kiro", "antigravity", "inventado"):
        with pytest.raises(ErrorIALocal):
            await ia.listar_modelos(proveedor)


async def _pulsar(interfaz, actualizacion, contexto, fila):
    boton = actualizacion.effective_message.reply_text.call_args.kwargs[
        "reply_markup"
    ].inline_keyboard[fila][0]
    actualizacion.callback_query = SimpleNamespace(data=boton.callback_data, answer=AsyncMock())
    await interfaz.elegir(actualizacion, contexto)
    return boton.callback_data


@pytest.mark.parametrize("proveedor,fila_cli", [("antigravity", 1), ("kiro", 2)])
@pytest.mark.parametrize("fila_modelo", [0, 1])
async def test_selector_cli_modelo_y_esfuerzo_opcional_y_auditoria(
    configuracion_cli, proveedor, fila_cli, fila_modelo
):
    gestor = SimpleNamespace(
        registrar_ia=AsyncMock(), _fabrica_sesiones=Mock(), _fabrica_transporte=Mock()
    )
    interfaz = InterfazIATelegram(
        gestor, configuracion_cli, AsyncMock(return_value=(1, 2, "admin"))
    )
    mensaje = SimpleNamespace(reply_text=AsyncMock(), reply_document=AsyncMock(), text="consulta")
    actualizacion = SimpleNamespace(effective_message=mensaje, callback_query=None)
    contexto = SimpleNamespace(args=[], user_data={})
    await interfaz.comando(actualizacion, contexto)
    viejo = await _pulsar(interfaz, actualizacion, contexto, fila_cli)
    await _pulsar(interfaz, actualizacion, contexto, fila_modelo)
    if fila_modelo == 0:
        assert CLAVE_IA not in contexto.user_data
        await _pulsar(interfaz, actualizacion, contexto, 1)
    modelo, esfuerzo = contexto.user_data[CLAVE_IA]
    assert modelo.proveedor == proveedor
    assert esfuerzo == ("high" if fila_modelo == 0 else "")
    assert CLAVE_MENU_IA not in contexto.user_data
    await interfaz.texto(actualizacion, contexto)
    await interfaz._tarea
    assert gestor.registrar_ia.call_args.kwargs["proveedor"] == proveedor
    assert gestor.registrar_ia.call_args.args[2] == "completada"
    actualizacion.callback_query.data = viejo
    await interfaz.elegir(actualizacion, contexto)
    assert "caducó" in mensaje.reply_text.call_args.args[0]
    contexto.args = ["estado"]
    await interfaz.comando(actualizacion, contexto)
    assert (
        "Antigravity" if proveedor == "antigravity" else "Kiro"
    ) in mensaje.reply_text.call_args.args[0]
