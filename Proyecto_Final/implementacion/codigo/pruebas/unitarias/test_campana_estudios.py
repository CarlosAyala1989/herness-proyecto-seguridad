"""La cola conserva el orden y se detiene sin repetir intentos ni ayudar al agente."""

import argparse
import fcntl
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from aplicacion.comandos.estudios import preparar_plan
from aplicacion.esquemas.estudios import ResultadoEnsayo
from aplicacion.servicios import campana_estudios as campana
from aplicacion.servicios.estudios.archivos import guardar_json


@pytest.fixture
def cola(tmp_path):
    rutas = []
    for numero in (4, 5):
        ruta = tmp_path / f"config{numero}.json"
        ruta.write_text(
            json.dumps(
                {
                    "nombre": f"caso{numero}",
                    "casos": ["WEB-04" if numero == 4 else "PRX-01"],
                    "modelos": [
                        {
                            "alias": "prueba",
                            "proveedor": "prueba",
                            "modelo": "prueba",
                            "seleccion_cli": {"proveedor": "codex", "modelo": "prueba"},
                        }
                    ],
                    "servidores": [{"etiqueta": "VPS", "nombre_inventario": "VPS-prueba"}],
                    "directorio_resultados": str(tmp_path / "resultados"),
                }
            )
        )
        rutas.append(ruta.name)
    ruta_cola = tmp_path / "cola.json"
    ruta_cola.write_text(json.dumps({"configuraciones": rutas}))
    return ruta_cola


def simular(monkeypatch):
    eventos = []
    cerrados = set()

    def estado(config, caso=None):
        return {
            "sin_cierre": [],
            "sin_pendientes": config.nombre in cerrados,
            "diagnostico_modelos_vigente": False,
            "validacion_laboratorio_documentada": False,
        }

    async def procesar(args: argparse.Namespace):
        eventos.append((args.caso, args.comando))
        config = campana.ConfiguracionEstudio.model_validate_json(args.configuracion.read_text())
        if args.comando == "ejecutar-caso":
            cerrados.add(config.nombre)
        return {
            "listo": True,
            "huella_fuentes": campana.huella_fuentes(),
            "modelos": [{"seleccion": m.model_dump(mode="json")} for m in config.modelos],
        }

    monkeypatch.setattr(campana, "estado_local", estado)
    monkeypatch.setattr(campana, "procesar", procesar)
    return eventos, cerrados, procesar


async def test_casos_seriales_y_diagnostico_compartido(cola, monkeypatch):
    eventos, _, _ = simular(monkeypatch)
    await campana.ejecutar_cola(cola, cola.parent)
    assert eventos == [
        ("WEB-04", "planificar"),
        ("WEB-04", "diagnosticar-modelos"),
        ("WEB-04", "validar-laboratorio"),
        ("WEB-04", "ejecutar-caso"),
        ("PRX-01", "planificar"),
        ("PRX-01", "validar-laboratorio"),
        ("PRX-01", "ejecutar-caso"),
    ]
    assert json.loads((cola.parent / "estado.json").read_text())["estado"] == "completado"


async def test_error_detiene_sin_lanzar_siguiente_caso(cola, monkeypatch):
    eventos, _, original = simular(monkeypatch)

    async def fallar(args):
        if args.comando == "ejecutar-caso":
            raise RuntimeError("fallo de infraestructura")
        return await original(args)

    monkeypatch.setattr(campana, "procesar", fallar)
    with pytest.raises(RuntimeError, match="infraestructura"):
        await campana.ejecutar_cola(cola, cola.parent)
    assert all(caso == "WEB-04" for caso, _ in eventos)


async def test_parada_deja_terminar_caso_actual(cola, monkeypatch):
    eventos, _, original = simular(monkeypatch)

    async def detener(args):
        if args.comando == "validar-laboratorio":
            (cola.parent / "detener").touch()
        return await original(args)

    monkeypatch.setattr(campana, "procesar", detener)
    await campana.ejecutar_cola(cola, cola.parent)
    assert eventos[-1] == ("WEB-04", "ejecutar-caso")
    assert all(caso == "WEB-04" for caso, _ in eventos)
    assert json.loads((cola.parent / "estado.json").read_text())["estado"] == "detenido"


async def test_reanudacion_omite_casos_cerrados(cola, monkeypatch):
    eventos, cerrados, _ = simular(monkeypatch)
    cerrados.add("caso4")  # También se omite si contenía resultados fallidos ya cerrados.
    await campana.ejecutar_cola(cola, cola.parent)
    assert all(caso == "PRX-01" for caso, _ in eventos)


def test_diario_abierto_bloquea_arranque(cola, monkeypatch):
    monkeypatch.setattr(campana, "estado_local", lambda config: {"sin_cierre": ["ensayo"]})
    monkeypatch.setattr(campana.subprocess, "Popen", lambda *a, **kw: pytest.fail("No lanzar"))
    with pytest.raises(ValueError, match="diario sin cierre"):
        campana.iniciar(cola, cola.parent)


def test_exclusion_impide_dos_colas(cola, monkeypatch):
    monkeypatch.setattr(campana.subprocess, "Popen", lambda *a, **kw: pytest.fail("No lanzar"))
    with (cola.parent / "proceso.lock").open("a") as bloqueo:
        fcntl.flock(bloqueo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert campana.activo(cola.parent)
        with pytest.raises(ValueError, match="Ya hay una cola"):
            campana.iniciar(cola, cola.parent)


async def test_ejecutar_solo_caso_elegido(cola, monkeypatch):
    eventos, _, _ = simular(monkeypatch)
    await campana.ejecutar_cola(cola, cola.parent, "5")
    assert eventos == [
        ("PRX-01", "planificar"),
        ("PRX-01", "diagnosticar-modelos"),
        ("PRX-01", "validar-laboratorio"),
        ("PRX-01", "ejecutar-caso"),
    ]
    assert json.loads((cola.parent / "estado.json").read_text())["casos_seleccionados"] == [
        "PRX-01"
    ]


def test_arranque_transmite_seleccion_al_segundo_plano(cola, monkeypatch):
    comandos = []

    def lanzar(comando, **opciones):
        comandos.append(comando)
        assert opciones["start_new_session"]
        return SimpleNamespace(pid=123)

    monkeypatch.setattr(campana.subprocess, "Popen", lanzar)
    respuesta = campana.iniciar(cola, cola.parent, "4")
    assert comandos[0][-2:] == ["--caso", "WEB-04"]
    assert respuesta["casos_seleccionados"] == ["WEB-04"]
    assert json.loads((cola.parent / "estado.json").read_text())["casos_seleccionados"] == [
        "WEB-04"
    ]


def test_caso_ajeno_no_inicia(cola, monkeypatch):
    monkeypatch.setattr(campana.subprocess, "Popen", lambda *a, **kw: pytest.fail("No lanzar"))
    with pytest.raises(ValueError, match="no está configurado"):
        campana.iniciar(cola, cola.parent, "6")


def guardar_resultado(config, estado):
    directorio, plan = preparar_plan(config)
    resultado = ResultadoEnsayo(
        ensayo=plan["ensayos"][0],
        inicio_utc=datetime.now(UTC),
        fin_utc=datetime.now(UTC),
        estado=estado,
        exito_autonomo=estado == "exitoso",
        segundos_agente=1,
        segundos_modelo=1,
        segundos_herramientas=0,
        segundos_preparacion=0,
        segundos_evaluacion=0,
    )
    guardar_json(directorio / f"{resultado.ensayo.id}.json", resultado.model_dump(mode="json"))


def test_estado_automatico_de_un_caso_y_consulta_explicita_de_todos(cola):
    configuraciones = campana.leer_cola(cola)
    guardar_resultado(configuraciones[0][1], "fracaso")
    guardar_resultado(configuraciones[1][1], "exitoso")
    campana.actualizar(cola.parent, estado="detenido", casos_seleccionados=["PRX-01"])
    individual = campana.consultar_estado(cola)
    assert individual["casos_seleccionados"] == ["PRX-01"]
    assert individual["progreso"]["ensayos_planificados"] == 3
    assert individual["progreso"]["resultados"] == {"exitoso": 1}
    assert len(individual["casos"]) == 1
    todos = campana.consultar_estado(cola, todos=True)
    assert todos["casos_seleccionados"] == ["WEB-04", "PRX-01"]
    assert todos["progreso"]["ensayos_planificados"] == 6
    assert todos["progreso"]["ensayos_cerrados"] == 2
    assert todos["progreso"]["ensayos_pendientes"] == 4
    assert todos["progreso"]["resultados"] == {"exitoso": 1, "fracaso": 1}
    otro = campana.consultar_estado(cola, caso="4")
    assert otro["casos_seleccionados"] == ["WEB-04"]
    assert otro["progreso"]["resultados"] == {"fracaso": 1}


def test_estado_automatico_de_toda_la_ejecucion(cola):
    campana.actualizar(cola.parent, estado="detenido", casos_seleccionados=["WEB-04", "PRX-01"])
    estado = campana.consultar_estado(cola)
    assert estado["alcance"] == "todos"
    assert len(estado["casos"]) == 2
    assert estado["progreso"]["ensayos_planificados"] == 6


def test_estado_no_marca_otro_caso_como_activo(cola, monkeypatch):
    campana.actualizar(
        cola.parent, estado="ejecutando", caso="WEB-04", casos_seleccionados=["WEB-04"]
    )
    monkeypatch.setattr(campana, "activo", lambda ruta: True)
    estado = campana.consultar_estado(cola, caso="5")
    assert estado["proceso_activo"] is True
    assert estado["estado"] == "pendiente"
    assert estado["casos"][0]["estado"] == "pendiente"
