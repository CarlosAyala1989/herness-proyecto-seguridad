"""Recorrido desde /hermes ia hasta una sesión local privada, sin red ni proveedores."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aplicacion.configuracion import Configuracion
from aplicacion.errores import ErrorIdentidadMensajeriaNoAutorizada, ErrorPermisoDenegado
from aplicacion.esquemas.acciones import SeleccionServidores
from aplicacion.interfaces.slack.bot import InterfazSlack
from aplicacion.modelos.enumeraciones import CanalAuditoria, ResultadoAuditoria, TipoCanalMensajeria
from aplicacion.servicios.cliente_sesion_ia import solicitar_sesion
from aplicacion.servicios.gestor_slack import GestorSlack
from aplicacion.servicios.sesion_ia import SesionHerramientasIA
from aplicacion.servicios.tipos_ia import ErrorIALocal, ModeloIA

IDENTIDAD = "T123:U456"
MODELO = ModeloIA("gpt-6-luna", "GPT-6-Luna", ("low", "high"))


@pytest.fixture
def entorno():
    cfg = Configuracion(
        _env_file=None,
        nombre_base_datos="pruebas",
        usuario_base_datos="pruebas",
        contrasena_base_datos="pruebas",
        ia_habilitada=True,
        id_propietario_slack=IDENTIDAD,
    )
    gestor = AsyncMock(spec=GestorSlack)
    bot = InterfazSlack(gestor, cfg)
    cliente = AsyncMock()
    app = Mock(client=cliente)
    bot.registrar(app)
    ia = bot._ia._ia
    ia.listar_modelos = AsyncMock(return_value=[MODELO])
    ia.ejecutar = AsyncMock(return_value="Resultado privado")
    respuesta = AsyncMock()
    ack = AsyncMock()

    async def enviar(texto: str, canal: str = "D123"):
        comando = {
            "command": "/hermes",
            "text": texto,
            "team_id": "T123",
            "user_id": "U456",
            "channel_id": canal,
        }
        await bot.recibir_comando(ack, comando, respuesta)
        return respuesta.call_args.kwargs["text"]

    async def elegir(indice: int = 0, *, valor: str | None = None, equipo: str = "T123"):
        if valor is None:
            opciones = respuesta.call_args.kwargs["blocks"][1]["elements"][0]["options"]
            valor = opciones[indice]["value"]
        cuerpo = {
            "team": {"id": equipo},
            "user": {"id": "U456"},
            "channel": {"id": "D123"},
            "actions": [{"action_id": "hermes_ia", "selected_option": {"value": valor}}],
        }
        await bot.elegir_ia(ack, cuerpo, respuesta)
        return respuesta.call_args.kwargs["text"]

    return SimpleNamespace(
        bot=bot,
        cfg=cfg,
        gestor=gestor,
        ia=ia,
        enviar=enviar,
        elegir=elegir,
        ack=ack,
        respuesta=respuesta,
        cliente=cliente,
        estado=bot._obtener_estado(IDENTIDAD),
    )


async def test_menu_luna_low_ejecucion_y_salida(entorno):
    e = entorno
    assert "/hermes ia" in await e.enviar("ia consulta")
    await e.enviar("ia")
    await e.elegir()
    e.ia.listar_modelos.assert_awaited_once_with("codex")
    await e.elegir()
    assert "gpt-6-luna · low" in await e.elegir()
    assert e.ack.await_count == 5
    assert "low" in await e.enviar("ia estado")
    e.estado.seleccion = SeleccionServidores(ids_servidores=[7])
    instruccion = "Consulta  únicamente\n" + "este servidor " * 60
    await e.enviar("ia " + instruccion)
    e.estado.seleccion.ids_servidores[0] = 22
    await e.estado.ia.tarea
    llamada = e.ia.ejecutar.call_args
    assert llamada.args == (MODELO, "low", instruccion)
    assert '"ids_servidores": [7]' in llamada.kwargs["instrucciones_sistema"]
    assert not llamada.kwargs["directorio"].exists()
    assert e.cliente.chat_postMessage.call_args.kwargs["channel"] == "D123"
    assert e.cliente.chat_postMessage.call_args.kwargs["text"] == "Resultado privado"
    assert e.cliente.chat_postMessage.call_args.kwargs["mrkdwn"] is False
    assert e.gestor.registrar_ia.call_args.args[2:] == ("completada", "gpt-6-luna", "low")
    assert all(c.args[0] == IDENTIDAD for c in e.gestor.registrar_ia.await_args_list)
    assert instruccion not in str(e.gestor.registrar_ia.await_args_list)
    await e.enviar("ia salir")
    assert e.estado.ia.seleccion is None


@pytest.mark.parametrize("caso", ["deshabilitada", "sin_propietario", "canal", "vinculo", "rol"])
async def test_denegar_antes_del_menu_y_cli(entorno, caso):
    e = entorno
    if caso == "deshabilitada":
        e.cfg.ia_habilitada = False
    if caso == "sin_propietario":
        e.cfg.id_propietario_slack = ""
    if caso == "vinculo":
        e.gestor.comprobar_acceso.side_effect = ErrorIdentidadMensajeriaNoAutorizada()
    if caso == "rol":
        e.gestor.registrar_ia.side_effect = ErrorPermisoDenegado("administrador_ia")
    await e.enviar("ia", "C123" if caso == "canal" else "D123")
    assert e.estado.ia.menu is None
    e.ia.listar_modelos.assert_not_awaited()
    e.ia.ejecutar.assert_not_awaited()


async def test_menu_aislado_caducado_o_reutilizado(entorno):
    e = entorno
    await e.enviar("ia modelos")
    valor = e.estado.ia.menu.codigo + ":0"
    assert "caducado" in await e.elegir(valor=valor, equipo="T999")
    e.estado.ia.menu.creado -= 301
    assert "caducado" in await e.elegir(valor=valor)
    await e.enviar("ia")
    valor = e.estado.ia.menu.codigo + ":0"
    await e.elegir()
    assert "caducado" in await e.elegir(valor=valor)
    e.ia.listar_modelos.assert_awaited_once()


async def test_modelo_sin_esfuerzo_y_archivo_largo(entorno):
    e = entorno
    modelo = ModeloIA("prueba", "Prueba", proveedor="kiro")
    e.ia.listar_modelos.return_value = [modelo]
    e.ia.ejecutar.return_value = "á" * 4000
    await e.enviar("ia")
    await e.elegir(2)
    await e.elegir()
    assert e.estado.ia.seleccion == (modelo, "")
    await e.enviar("ia consulta")
    await e.estado.ia.tarea
    archivo = e.cliente.files_upload_v2.call_args.kwargs
    assert archivo["channel"] == "D123" and archivo["filename"] == "respuesta_kiro.md"
    assert archivo["content"].decode() == "á" * 4000


@pytest.mark.parametrize("cerrar", [True, False])
async def test_tarea_unica_y_cancelacion(entorno, cerrar):
    e = entorno
    inicio = asyncio.Event()

    async def esperar(*args, **kwargs):
        inicio.set()
        await asyncio.Event().wait()

    e.ia.ejecutar.side_effect = esperar
    e.estado.ia.seleccion = (MODELO, "low")
    await asyncio.gather(e.enviar("ia primera"), e.enviar("ia segunda"))
    await asyncio.wait_for(inicio.wait(), timeout=2)
    e.ia.ejecutar.assert_awaited_once()
    assert "en ejecución" in await e.enviar("ia estado")
    if cerrar:
        await e.bot.cerrar()
    else:
        assert "detenida" in await e.enviar("ia detener")
    assert e.estado.ia.tarea.cancelled()
    assert e.gestor.registrar_ia.call_args.args[2] == "interrumpida"
    e.cliente.chat_postMessage.assert_not_awaited()


async def test_revocacion_antes_de_entregar(entorno):
    e = entorno
    e.estado.ia.seleccion = (MODELO, "low")
    e.gestor.registrar_ia.side_effect = [None, None, ErrorPermisoDenegado("administrador_ia")]
    await e.enviar("ia consulta")
    await e.estado.ia.tarea
    e.cliente.chat_postMessage.assert_not_awaited()
    e.cliente.files_upload_v2.assert_not_awaited()


async def test_error_del_cli_auditado_y_comunicado(entorno):
    e = entorno
    e.estado.ia.seleccion = (MODELO, "low")
    e.ia.ejecutar.side_effect = ErrorIALocal("Cuota agotada.")
    await e.enviar("ia consulta")
    await e.estado.ia.tarea
    assert e.gestor.registrar_ia.call_args.args[2] == "error"
    assert e.cliente.chat_postMessage.call_args.kwargs["text"] == "Cuota agotada."


@pytest.mark.parametrize(
    "identidad,rol",
    [(IDENTIDAD, "administrador"), ("T999:U456", "administrador"), (IDENTIDAD, "operador")],
)
async def test_sesion_conserva_identidad_permisos_y_auditoria_slack(
    entorno, monkeypatch, identidad, rol
):
    sesion = AsyncMock(spec=AsyncSession)
    sesion.__aenter__.return_value = sesion
    usuario = SimpleNamespace(
        id_usuario=7, nombre_usuario="prueba", roles=[SimpleNamespace(nombre=rol)]
    )
    resolver = AsyncMock(return_value=usuario)
    monkeypatch.setattr(
        "aplicacion.servicios.gestor_mensajeria.obtener_usuario_por_identidad", resolver
    )
    gestor = GestorSlack(lambda: sesion, Mock(), entorno.cfg)
    if identidad != IDENTIDAD or rol != "administrador":
        with pytest.raises(ErrorPermisoDenegado):
            await gestor.registrar_ia(identidad, "evento", "autorizacion")
        assert sesion.add.call_args.args[0].resultado == ResultadoAuditoria.DENEGADO
        return
    async with SesionHerramientasIA(gestor, entorno.cfg, (identidad, "evento", "admin")) as tarea:
        await solicitar_sesion(tarea.archivo, "GET", "/api/v1/ia/estado")
        assert tarea._gestor._fabrica_transporte != gestor._fabrica_transporte
        assert tarea._gestor.crear_contexto(identidad, "evento").canal == CanalAuditoria.SLACK
    assert resolver.call_args.args[1:3] == (TipoCanalMensajeria.SLACK, identidad)
    registro = sesion.add.call_args.args[0]
    assert registro.canal == CanalAuditoria.SLACK
    assert registro.identificador_solicitud == "sl:evento"
