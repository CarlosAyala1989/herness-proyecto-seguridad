"""Cliente experimental común para APIs y las CLI elegidas por el investigador."""

import asyncio
import json
import os
import shutil
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import aiohttp

from aplicacion.esquemas.estudios import ModeloExperimental, UsoTokens
from aplicacion.servicios.procesos_ia import terminar_proceso


class ErrorProveedor(RuntimeError):
    """Fallo de transporte, cuota o configuración; nunca contiene cuerpos HTTP o claves."""


class ErrorACP(ErrorProveedor):
    """Error estructurado de ACP conservado solo para compatibilidad de protocolo."""

    def __init__(
        self, codigo: int | None, datos: Any, mensaje: str, metodo: str | None = None
    ) -> None:
        self.codigo = codigo
        self.datos = datos if isinstance(datos, dict) else {}
        self.metodo = metodo
        self.categoria = _motivo_cli(mensaje.encode(), b"")
        super().__init__(f"Kiro ACP rechazó {metodo or 'la solicitud'}: {self.categoria}.")


def validar_opcion_acp(
    id_opcion: str,
    valor: str,
    opciones: list[dict[str, Any]],
    *,
    permitir_catalogo_incompleto: bool = False,
) -> dict[str, Any] | None:
    """Distingue un catálogo incompleto de una selección realmente no anunciada."""
    opcion = next((o for o in opciones if isinstance(o, dict) and o.get("id") == id_opcion), None)
    permitidos = {
        o.get("value")
        for o in (opcion or {}).get("options", [])
        if isinstance(o, dict) and isinstance(o.get("value"), str)
    }
    if opcion is None or not permitidos:
        if permitir_catalogo_incompleto:
            return None
        raise ErrorProveedor("Kiro devolvió un catálogo de configuración incompleto.")
    if valor not in permitidos:
        if id_opcion == "model":
            raise ErrorProveedor("Kiro no anuncia el modelo seleccionado.")
        raise ErrorProveedor("Kiro no anuncia el esfuerzo seleccionado.")
    return opcion


def herramienta_mcp_hermes_verificada(llamada: dict[str, Any]) -> bool:
    """Reconoce solo identidad MCP resuelta por Kiro, nunca títulos visibles o texto del LLM."""
    metadatos_kiro = (llamada.get("_meta") or {}).get("kiro") or {}
    identidad = (metadatos_kiro.get("mcpTool") or {}).get("identity") or {}
    return identidad.get("serverName") == "hermes" and identidad.get("toolName") in {
        "ejecutar",
        "finalizar",
        "pedir_ayuda",
    }


def extraer_uso(respuesta: dict) -> UsoTokens:
    uso = respuesta.get("usage") or {}
    entrada = uso.get("prompt_tokens")
    salida = uso.get("completion_tokens")
    cache = (uso.get("prompt_tokens_details") or {}).get("cached_tokens")
    if cache is None:
        cache = uso.get("prompt_cache_hit_tokens")
    razonamiento = (uso.get("completion_tokens_details") or {}).get("reasoning_tokens")
    total = uso.get("total_tokens")
    if total is None and entrada is not None and salida is not None:
        total = entrada + salida
    return UsoTokens(
        entrada=entrada,
        salida=salida,
        total=total,
        cache=cache,
        razonamiento=razonamiento,
        origen="informado_proveedor" if uso else "no_disponible",
    )


def sumar_uso(usos: list[UsoTokens]) -> UsoTokens:
    def suma(campo: str) -> int | None:
        valores = [getattr(uso, campo) for uso in usos]
        return sum(valores) if valores and all(v is not None for v in valores) else None

    medidas = [uso.uso_proveedor for uso in usos]
    unidades = {uso.unidad_uso_proveedor for uso in usos}
    medida_completa = bool(usos) and all(medida is not None for medida in medidas)
    medida_completa = medida_completa and len(unidades) == 1 and None not in unidades

    return UsoTokens(
        **{campo: suma(campo) for campo in ("entrada", "salida", "total", "cache", "razonamiento")},
        origen="informado_proveedor"
        if usos and all(u.total is not None for u in usos)
        else "no_disponible",
        uso_proveedor=sum(medidas) if medida_completa else None,
        unidad_uso_proveedor=next(iter(unidades)) if medida_completa else None,
        origen_uso_proveedor="informado_proveedor" if medida_completa else "no_disponible",
    )


def _uso_cli(documentos: list[dict[str, Any]]) -> UsoTokens:
    """Extrae métricas de uso expuestas por distintas CLI sin estimar tokens."""
    candidatos: list[dict[str, Any]] = []
    nombres_uso = {
        "usage",
        "token_usage",
        "tokenUsage",
        "usageMetadata",
        "usage_metadata",
        "promptTurnSummaries",
        "prompt_turn_summaries",
    }
    nombres_tokens = {
        "prompt_tokens",
        "promptTokens",
        "input_tokens",
        "inputTokens",
        "inputTokenCount",
        "promptTokenCount",
        "completion_tokens",
        "completionTokens",
        "completionTokenCount",
        "output_tokens",
        "outputTokens",
        "outputTokenCount",
        "candidatesTokenCount",
        "total_tokens",
        "totalTokens",
        "totalTokenCount",
        "totalInputTokens",
        "totalOutputTokens",
    }

    def visitar(valor: Any) -> None:
        if isinstance(valor, dict):
            for clave, hijo in valor.items():
                if clave in nombres_uso and isinstance(hijo, dict):
                    candidatos.append(hijo)
                elif clave in nombres_uso and isinstance(hijo, list):
                    candidatos.extend(x for x in hijo if isinstance(x, dict))
                if clave in nombres_tokens or (
                    "token" in clave.lower()
                    and isinstance(hijo, int)
                    and not isinstance(hijo, bool)
                ):
                    candidatos.append(valor)
                visitar(hijo)
        elif isinstance(valor, list):
            for hijo in valor:
                visitar(hijo)

    for documento in documentos:
        visitar(documento)
    entrada_total = salida_total = total_tokens = cache_total = razonamiento_total = None
    uso_proveedor = None
    unidad_uso_proveedor = None
    for candidato in reversed(candidatos):
        entrada = next(
            (
                candidato[k]
                for k in (
                    "prompt_tokens",
                    "promptTokens",
                    "prompt_token_count",
                    "input_tokens",
                    "inputTokens",
                    "inputTokenCount",
                    "inputTokensUsed",
                    "inputContextTokens",
                    "totalInputTokens",
                    "promptTokenCount",
                )
                if isinstance(candidato.get(k), int) and not isinstance(candidato[k], bool)
            ),
            None,
        )
        salida = next(
            (
                candidato[k]
                for k in (
                    "completion_tokens",
                    "completionTokens",
                    "completionTokenCount",
                    "completion_token_count",
                    "output_tokens",
                    "outputTokens",
                    "outputTokenCount",
                    "outputTokensUsed",
                    "totalOutputTokens",
                    "candidatesTokenCount",
                )
                if isinstance(candidato.get(k), int) and not isinstance(candidato[k], bool)
            ),
            None,
        )
        total = next(
            (
                candidato[k]
                for k in ("total_tokens", "totalTokens", "totalTokenCount")
                if isinstance(candidato.get(k), int) and not isinstance(candidato[k], bool)
            ),
            None,
        )
        if total is None and entrada is not None and salida is not None:
            total = entrada + salida
        if (
            total is not None or entrada is not None or salida is not None
        ) and total_tokens is None:
            detalles = (
                candidato.get("prompt_tokens_details") or candidato.get("inputTokenDetails") or {}
            )
            salida_detalles = (
                candidato.get("completion_tokens_details")
                or candidato.get("outputTokenDetails")
                or {}
            )
            cache = next(
                (
                    detalles[k]
                    for k in ("cached_tokens", "cachedTokens")
                    if isinstance(detalles, dict) and isinstance(detalles.get(k), int)
                ),
                candidato.get("cache_read_tokens"),
            )
            razonamiento = next(
                (
                    salida_detalles[k]
                    for k in ("reasoning_tokens", "reasoningTokens", "thoughtsTokenCount")
                    if isinstance(salida_detalles, dict) and isinstance(salida_detalles.get(k), int)
                ),
                candidato.get("thinking_tokens"),
            )
            entrada_total = entrada
            salida_total = salida
            total_tokens = total
            cache_total = cache
            razonamiento_total = razonamiento

        medida = candidato.get("usage")
        unidad = candidato.get("unitPlural") or candidato.get("unit")
        if (
            uso_proveedor is None
            and isinstance(medida, (int, float))
            and not isinstance(medida, bool)
            and medida >= 0
            and isinstance(unidad, str)
            and unidad.strip()
        ):
            uso_proveedor = float(medida)
            unidad_uso_proveedor = unidad.strip()

    return UsoTokens(
        entrada=entrada_total,
        salida=salida_total,
        total=total_tokens,
        cache=cache_total,
        razonamiento=razonamiento_total,
        origen=(
            "informado_proveedor"
            if total_tokens is not None or entrada_total is not None or salida_total is not None
            else "no_disponible"
        ),
        uso_proveedor=uso_proveedor,
        unidad_uso_proveedor=unidad_uso_proveedor,
        origen_uso_proveedor="informado_proveedor"
        if uso_proveedor is not None
        else "no_disponible",
    )


def _texto_cli(valor: Any) -> str | None:
    if isinstance(valor, str):
        return valor
    if isinstance(valor, list):
        partes = [
            texto
            for elemento in valor
            if isinstance(elemento, dict)
            and (texto := _texto_cli(elemento.get("text") or elemento.get("content")))
        ]
        return "\n".join(partes) if partes else None
    if isinstance(valor, dict):
        for clave in ("text", "response", "output", "result", "content", "final"):
            if clave in valor and (texto := _texto_cli(valor[clave])):
                return texto
    return None


def _mensaje_herramienta(texto: str) -> dict:
    original = texto
    texto = texto.strip()
    if texto.startswith("```"):
        texto = texto.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        salida = json.loads(texto)
    except (TypeError, ValueError):
        # Algunas CLI entregan prosa y después el JSON. Aceptar solo una acción
        # completa, nunca inferir comandos del texto ni ejecutar acciones ambiguas.
        candidatos = []
        decodificador = json.JSONDecoder()
        for indice, caracter in enumerate(texto):
            if caracter != "{":
                continue
            try:
                objeto, _ = decodificador.raw_decode(texto[indice:])
            except ValueError:
                continue
            if (
                isinstance(objeto, dict)
                and set(objeto) == {"herramienta", "argumentos"}
                and objeto.get("herramienta") in {"ejecutar", "finalizar", "pedir_ayuda"}
            ):
                candidatos.append(objeto)
        if len(candidatos) != 1:
            return {"role": "assistant", "content": original}
        salida = candidatos[0]
    if not isinstance(salida, dict):
        return {"role": "assistant", "content": texto}
    nombre = salida.get("herramienta")
    argumentos = salida.get("argumentos")
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos)
        except ValueError:
            return {"role": "assistant", "content": texto}
    if not isinstance(nombre, str) or not isinstance(argumentos, dict):
        return {"role": "assistant", "content": texto}
    campos_por_herramienta = {
        "ejecutar": {"comando"},
        "finalizar": {"exito", "diagnostico", "evidencias"},
        "pedir_ayuda": {"motivo"},
    }
    campos = campos_por_herramienta.get(nombre)
    if campos and set(argumentos) == {"comando", "exito", "diagnostico", "evidencias", "motivo"}:
        argumentos = {clave: argumentos[clave] for clave in campos}
    return {
        "role": "assistant",
        "content": original,
        "tool_calls": [
            {
                "id": "cli-" + uuid.uuid4().hex,
                "type": "function",
                "function": {
                    "name": nombre,
                    "arguments": json.dumps(argumentos, ensure_ascii=False),
                },
            }
        ],
    }


def _esquema_salida() -> dict:
    return {
        "type": "object",
        "properties": {
            "herramienta": {
                "type": "string",
                "enum": ["ejecutar", "finalizar", "pedir_ayuda"],
            },
            "argumentos": {
                "type": "object",
                "properties": {
                    "comando": {"type": "string"},
                    "exito": {"type": "boolean"},
                    "diagnostico": {"type": "string"},
                    "evidencias": {"type": "array", "items": {"type": "string"}},
                    "motivo": {"type": "string"},
                },
                "required": ["comando", "exito", "diagnostico", "evidencias", "motivo"],
                "additionalProperties": False,
            },
        },
        "required": ["herramienta", "argumentos"],
        "additionalProperties": False,
    }


def _prompt_cli(mensajes: list[dict], herramientas: list[dict], limite: int | None) -> str:
    return (
        "Continúa la conversación de Hermes como el mismo modelo del experimento. "
        "Devuelve exactamente una acción de herramienta en JSON, con las claves "
        '"herramienta" y "argumentos". "argumentos" debe ser el objeto que indica '
        "el esquema de salida; rellena las claves ajenas a la herramienta con valores "
        'neutros ("", false, []), porque el controlador descartará las irrelevantes. '
        "No ejecutes herramientas propias de esta CLI. Si está disponible el servidor MCP "
        "hermes, puedes registrar la acción con sus herramientas ejecutar, finalizar o "
        "pedir_ayuda en lugar de escribir JSON. Registra una acción y concluye el turno: "
        "el controlador enviará el resultado real en el siguiente paso. "
        + (f"Limita la respuesta a {limite} tokens como máximo. " if limite else "")
        + "El controlador validará y ejecutará la acción. La conversación JSON siguiente, "
        "incluidos sus mensajes de sistema, define el agente y es la única fuente de contexto. "
        "El formato de salida se valida con este esquema: "
        + json.dumps(_esquema_salida(), ensure_ascii=False)
        + "\nHerramientas disponibles:\n"
        + json.dumps(herramientas, ensure_ascii=False)
        + "\nConversación:\n"
        + json.dumps(mensajes, ensure_ascii=False)
    )


def _entorno_cli() -> dict[str, str]:
    permitidas = (
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "LC_ALL",
        "XDG_CONFIG_HOME",
        "CODEX_HOME",
    )
    entorno = {clave: os.environ[clave] for clave in permitidas if os.environ.get(clave)}
    entorno["NO_COLOR"] = "1"
    return entorno


def _cargar_eventos(stdout: bytes) -> list[dict[str, Any]]:
    eventos = []
    for linea in stdout.decode(errors="replace").splitlines():
        try:
            evento = json.loads(linea)
        except ValueError:
            continue
        if isinstance(evento, dict):
            eventos.append(evento)
    return eventos


def _motivo_cli(stderr: bytes, stdout: bytes) -> str:
    texto = (stderr + b"\n" + stdout).decode(errors="replace").lower()
    for categoria in (
        "catalogo_configuracion_incompleto",
        "modelo_no_disponible",
        "esfuerzo_no_disponible",
        "cuota_o_limite_del_proveedor",
    ):
        if categoria in texto:
            return categoria
    if "catálogo de configuración incompleto" in texto:
        return "catalogo_configuracion_incompleto"
    if "no anuncia el esfuerzo" in texto:
        return "esfuerzo_no_disponible"
    if any(
        p in texto for p in ("unauthorized", "authentication", "not logged in", "login required")
    ):
        return "sesion_no_autorizada"
    if any(
        p in texto
        for p in (
            "model not found",
            "unknown model",
            "unsupported model",
            "no anuncia el modelo",
            "model is not available",
        )
    ):
        return "modelo_no_disponible"
    if any(
        p in texto
        for p in (
            "quota",
            "rate limit",
            "too many requests",
            "monthly usage limit",
            "usage limit",
            "monthly limit",
        )
    ):
        return "cuota_o_limite_del_proveedor"
    if "schema" in texto and any(p in texto for p in ("invalid", "unsupported", "parse", "error")):
        return "esquema_estructurado_rechazado"
    if any(p in texto for p in ("unknown flag", "unexpected argument", "unrecognized option")):
        return "opcion_cli_no_admitida"
    if any(p in texto for p in ("network", "connection", "timed out", "dns")):
        return "error_de_conexion"
    return "respuesta_cli_no_valida"


async def _leer_stderr_limitado(proceso: asyncio.subprocess.Process) -> bytes:
    """Drena registros locales para que no bloqueen ACP y conserva solo una cola acotada."""
    if proceso.stderr is None:
        return b""
    cola = bytearray()
    while bloque := await proceso.stderr.read(4096):
        cola.extend(bloque)
        if len(cola) > 65536:
            del cola[:-65536]
    return bytes(cola)


async def _comunicar_cli(
    proceso: asyncio.subprocess.Process, entrada: bytes | None, espera: float
) -> tuple[bytes, bytes]:
    """No impone duración de turno: solo detecta silencio en ambos canales."""
    salida = bytearray()
    error = bytearray()
    actividad = asyncio.Event()

    async def leer(lector, destino):
        while bloque := await lector.read(65536):
            destino.extend(bloque)
            actividad.set()

    async def vigilar():
        while True:
            actividad.clear()
            try:
                await asyncio.wait_for(actividad.wait(), espera)
            except TimeoutError:
                raise ErrorProveedor("CLI sin actividad durante el plazo de espera.") from None

    if proceso.stdin:
        if entrada:
            proceso.stdin.write(entrada)
            await proceso.stdin.drain()
        proceso.stdin.close()
    vigilancia = asyncio.create_task(vigilar())
    lectura = asyncio.gather(
        leer(proceso.stdout, salida), leer(proceso.stderr, error), proceso.wait()
    )
    try:
        terminadas, _ = await asyncio.wait(
            [lectura, vigilancia], return_when=asyncio.FIRST_COMPLETED
        )
        for tarea in terminadas:
            await tarea
        return bytes(salida), bytes(error)
    finally:
        vigilancia.cancel()
        lectura.cancel()
        await asyncio.gather(vigilancia, lectura, return_exceptions=True)


def _respuesta_cli(proveedor: str, stdout: bytes) -> tuple[dict, UsoTokens, str | None]:
    eventos = _cargar_eventos(stdout)
    texto = None
    if proveedor == "codex":
        for evento in eventos:
            elemento = evento.get("item")
            if (
                evento.get("type") == "item.completed"
                and isinstance(elemento, dict)
                and elemento.get("type") == "agent_message"
            ):
                texto = _texto_cli(elemento)
        if texto is None:
            for evento in reversed(eventos):
                if evento.get("type") in {"turn.completed", "response.completed"}:
                    texto = _texto_cli(evento)
                    if texto:
                        break
    elif proveedor == "antigravity":
        for evento in reversed(eventos):
            if evento.get("event") == "result":
                texto = _texto_cli(evento.get("result"))
                break
        if texto is None and len(eventos) == 1:
            texto = _texto_cli(eventos[0])
        if texto is None:
            try:
                texto = _texto_cli(json.loads(stdout)) if stdout else None
            except ValueError:
                pass
    else:
        partes = []
        for evento in eventos:
            actualizacion = (evento.get("params") or {}).get("update")
            if not isinstance(actualizacion, dict):
                actualizacion = evento.get("update")
            if isinstance(actualizacion, dict) and actualizacion.get("sessionUpdate") in {
                "agent_message_chunk",
                "agent_message",
            }:
                contenido = actualizacion.get("content")
                if isinstance(contenido, dict) and isinstance(contenido.get("text"), str):
                    partes.append(contenido["text"])
            elif evento.get("type") in {"assistant", "message", "result"}:
                fragmento = _texto_cli(evento)
                if fragmento:
                    partes.append(fragmento)
        texto = "".join(partes) if partes else None
    if texto is None:
        texto = stdout.decode(errors="replace").strip()
        if proveedor == "antigravity" and texto:
            try:
                texto = _texto_cli(json.loads(texto)) or texto
            except ValueError:
                pass
    if not texto:
        raise ErrorProveedor(f"La CLI {proveedor} no devolvió una acción estructurada.")
    uso = _uso_cli(eventos)
    return _mensaje_herramienta(texto), uso, texto


def calcular_coste(uso: UsoTokens, modelo: ModeloExperimental) -> float | None:
    tarifa = modelo.tarifas
    if tarifa is None or uso.entrada is None or uso.salida is None:
        return None
    if tarifa.cache_por_millon is not None and uso.cache is None:
        return None
    cache = uso.cache or 0
    if cache > uso.entrada:
        return None
    precio_cache = tarifa.cache_por_millon
    if precio_cache is None:
        precio_cache = tarifa.entrada_por_millon
    return (
        (uso.entrada - cache) * tarifa.entrada_por_millon
        + cache * precio_cache
        + uso.salida * tarifa.salida_por_millon
    ) / 1_000_000


@dataclass
class RespuestaModelo:
    mensaje: dict
    uso: UsoTokens
    segundos: float
    modelo_informado: str | None = None
    huella_proveedor: str | None = None


class ClienteModelo:
    def __init__(
        self,
        modelo: ModeloExperimental,
        sesion: aiohttp.ClientSession,
        espera_inactividad: float = 600,
    ) -> None:
        self.modelo = modelo
        self.sesion = sesion
        self.espera_inactividad = espera_inactividad

    async def responder(
        self, mensajes: list[dict], herramientas: list[dict], limite: int | None, temperatura: float
    ) -> RespuestaModelo:
        if self.modelo.seleccion_cli:
            return await self._responder_cli(mensajes, herramientas, limite)
        if not self.modelo.url_base or not self.modelo.variable_clave:
            raise ErrorProveedor(f"Falta vincular la conexión API de {self.modelo.alias}.")
        clave = os.environ.get(self.modelo.variable_clave)
        if not clave:
            raise ErrorProveedor(f"Falta la variable {self.modelo.variable_clave}.")
        cuerpo = {
            "model": self.modelo.modelo,
            "messages": mensajes,
            "tools": herramientas,
            "tool_choice": "auto",
            "temperature": temperatura,
            **self.modelo.parametros,
        }
        if limite is not None:
            cuerpo[self.modelo.campo_limite_tokens] = limite
        inicio = perf_counter()
        try:
            async with self.sesion.post(
                f"{self.modelo.url_base}/chat/completions",
                json=cuerpo,
                headers={"Authorization": f"Bearer {clave}"},
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=None, sock_read=self.espera_inactividad),
            ) as respuesta:
                if respuesta.status != 200:
                    raise ErrorProveedor(
                        f"HTTP {respuesta.status} del proveedor {self.modelo.alias}."
                    )
                # La respuesta completa vive solo en memoria: puede contener metadatos opacos
                # necesarios para continuar herramientas. La traza nunca guarda razonamiento.
                datos_crudos = bytearray()
                async for bloque in respuesta.content.iter_chunked(65536):
                    datos_crudos.extend(bloque)
                datos = json.loads(datos_crudos)
                mensaje = datos["choices"][0]["message"]
                if mensaje.get("role") != "assistant":
                    raise ValueError("Rol inválido")
                uso = extraer_uso(datos)
                return RespuestaModelo(
                    mensaje,
                    uso,
                    perf_counter() - inicio,
                    datos.get("model"),
                    datos.get("system_fingerprint"),
                )
        except (
            aiohttp.ClientError,
            TimeoutError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
        ) as error:
            raise ErrorProveedor(
                f"Respuesta o transporte inválido: {type(error).__name__}."
            ) from None

    async def _responder_cli(
        self, mensajes: list[dict], herramientas: list[dict], limite: int | None
    ) -> RespuestaModelo:
        seleccion = self.modelo.seleccion_cli
        if seleccion is None:
            raise ErrorProveedor("Falta la selección de la CLI experimental.")
        ejecutable = {
            "codex": "codex",
            "antigravity": "agy",
            "kiro": "kiro-cli",
        }[seleccion.proveedor]
        ruta_ejecutable = shutil.which(ejecutable)
        if not ruta_ejecutable:
            raise ErrorProveedor(f"No se encontró la CLI {ejecutable} para {self.modelo.alias}.")

        prompt = _prompt_cli(mensajes, herramientas, limite)
        inicio = perf_counter()
        with tempfile.TemporaryDirectory(prefix="hermes-estudio-cli-") as directorio:
            entorno = _entorno_cli()
            if seleccion.proveedor in {"kiro", "antigravity"}:
                return await self._responder_acp(
                    ruta_ejecutable, prompt, seleccion, directorio, entorno, inicio
                )
            esquema = os.path.join(directorio, "respuesta.schema.json")
            await asyncio.to_thread(
                Path(esquema).write_text,
                json.dumps(_esquema_salida(), ensure_ascii=False),
                encoding="utf-8",
            )
            if seleccion.proveedor == "codex":
                comando = [
                    ruta_ejecutable,
                    "exec",
                    "--model",
                    seleccion.modelo,
                    "--sandbox",
                    "read-only",
                    "--skip-git-repo-check",
                    "--ephemeral",
                    "--json",
                    "--output-schema",
                    esquema,
                    "--cd",
                    directorio,
                ]
                if seleccion.esfuerzo:
                    comando += ["--config", f'model_reasoning_effort="{seleccion.esfuerzo}"']
                comando.append("-")
                entrada = prompt.encode()
            else:
                raise ErrorProveedor("Proveedor CLI experimental no admitido.")
            try:
                proceso = await asyncio.create_subprocess_exec(
                    *comando,
                    cwd=directorio,
                    env=entorno,
                    stdin=asyncio.subprocess.PIPE
                    if entrada is not None
                    else asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    start_new_session=True,
                )
                try:
                    stdout, stderr = await _comunicar_cli(proceso, entrada, self.espera_inactividad)
                except BaseException:
                    await terminar_proceso(proceso)
                    raise
            except FileNotFoundError:
                raise ErrorProveedor(f"No se pudo iniciar la CLI {ejecutable}.") from None
            except (OSError, ValueError) as error:
                raise ErrorProveedor(
                    f"Falló la CLI {seleccion.proveedor}: {type(error).__name__}."
                ) from None
            if proceso.returncode != 0:
                raise ErrorProveedor(
                    f"La CLI {seleccion.proveedor} terminó con código {proceso.returncode}: "
                    f"{_motivo_cli(stderr, stdout)}."
                )
            mensaje, uso, _texto = _respuesta_cli(seleccion.proveedor, stdout)
            return RespuestaModelo(
                mensaje=mensaje,
                uso=uso,
                segundos=perf_counter() - inicio,
                modelo_informado=seleccion.modelo,
                huella_proveedor=None,
            )

    async def _responder_acp(
        self,
        ejecutable: str,
        prompt: str,
        seleccion: Any,
        directorio: str,
        entorno: dict[str, str],
        inicio: float,
    ) -> RespuestaModelo:
        registro_acciones = Path(directorio) / "acciones-hermes.jsonl"
        servidor_mcp = {
            "name": "hermes",
            "command": sys.executable,
            "args": ["-m", "aplicacion.servicios.estudios.puente_mcp", str(registro_acciones)],
            "env": [],
        }
        kiro = seleccion.proveedor == "kiro"
        comando = (
            [ejecutable, "acp", "--agent-engine=v3", "--auth-method=cli"]
            if kiro
            else [ejecutable, "acp", "--sandbox"]
        )
        modelo_acp = seleccion.modelo
        if not kiro and seleccion.esfuerzo and not modelo_acp.endswith("-" + seleccion.esfuerzo):
            modelo_acp += "-" + seleccion.esfuerzo
        try:
            proceso = await asyncio.create_subprocess_exec(
                *comando,
                cwd=directorio,
                env=entorno,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
                limit=16_777_216,
            )
        except FileNotFoundError:
            raise ErrorProveedor("No se pudo iniciar la CLI kiro-cli.") from None
        except (OSError, ValueError) as error:
            raise ErrorProveedor(f"Falló la CLI kiro: {type(error).__name__}.") from None

        eventos: list[dict[str, Any]] = []
        identificador = 0
        tarea_stderr = asyncio.create_task(_leer_stderr_limitado(proceso))

        async def enviar(documento: dict[str, Any]) -> None:
            if proceso.stdin is None:
                raise ErrorProveedor("El canal ACP de Kiro no está disponible.")
            linea = json.dumps(documento, ensure_ascii=False, separators=(",", ":")) + "\n"
            proceso.stdin.write(linea.encode())
            try:
                await proceso.stdin.drain()
            except (BrokenPipeError, ConnectionError):
                raise ErrorProveedor("Kiro cerró el canal ACP durante la solicitud.") from None

        async def esperar_respuesta(id_esperado: int, metodo_esperado: str) -> dict[str, Any]:
            while True:
                if proceso.stdout is None:
                    raise ErrorProveedor("El canal ACP de Kiro no está disponible.")
                linea = await asyncio.wait_for(proceso.stdout.readline(), self.espera_inactividad)
                if not linea:
                    error = await tarea_stderr
                    raise ErrorProveedor(
                        f"Kiro cerró ACP sin completar la solicitud: {_motivo_cli(error, b'')}."
                    )
                try:
                    documento = json.loads(linea)
                except ValueError:
                    raise ErrorProveedor("Kiro devolvió un evento ACP no válido.") from None
                if not isinstance(documento, dict):
                    continue
                metodo = documento.get("method")
                if isinstance(metodo, str):
                    if metodo == "session/request_permission" and "id" in documento:
                        parametros = documento.get("params") or {}
                        opciones = parametros.get("options") or []
                        llamada = parametros.get("toolCall") or {}
                        es_hermes = herramienta_mcp_hermes_verificada(llamada)
                        rechazo = next(
                            (
                                opcion
                                for opcion in opciones
                                if isinstance(opcion, dict)
                                and opcion.get("kind")
                                == ("allow_once" if es_hermes else "reject_once")
                                and isinstance(opcion.get("optionId"), str)
                            ),
                            None,
                        )
                        if rechazo:
                            await enviar(
                                {
                                    "jsonrpc": "2.0",
                                    "id": documento["id"],
                                    "result": {
                                        "outcome": {
                                            "outcome": "selected",
                                            "optionId": rechazo["optionId"],
                                        }
                                    },
                                }
                            )
                        else:
                            await enviar(
                                {
                                    "jsonrpc": "2.0",
                                    "id": documento["id"],
                                    "error": {
                                        "code": -32000,
                                        "message": "Hermes no autoriza herramientas nativas de Kiro.",
                                    },
                                }
                            )
                    elif "id" in documento:
                        await enviar(
                            {
                                "jsonrpc": "2.0",
                                "id": documento["id"],
                                "error": {
                                    "code": -32601,
                                    "message": "Solicitud ACP no admitida por Hermes.",
                                },
                            }
                        )
                    else:
                        eventos.append(documento)
                    continue
                if documento.get("id") != id_esperado:
                    continue
                if "error" in documento:
                    detalle = documento["error"]
                    if isinstance(detalle, dict):
                        raise ErrorACP(
                            detalle.get("code"),
                            detalle.get("data"),
                            str(detalle.get("message", "")),
                            metodo_esperado,
                        )
                    raise ErrorACP(None, None, "")
                resultado = documento.get("result")
                if not isinstance(resultado, dict):
                    raise ErrorProveedor("Kiro ACP devolvió una respuesta vacía.")
                return resultado

        async def fijar_opcion(
            id_opcion: str, valor: str, opciones_actuales: list[dict[str, Any]]
        ) -> list[dict[str, Any]]:
            nonlocal identificador
            opcion = validar_opcion_acp(
                id_opcion,
                valor,
                opciones_actuales,
                permitir_catalogo_incompleto=True,
            )
            actual = opcion.get("currentValue") if opcion else None
            if actual == valor:
                return opciones_actuales
            identificador += 1
            await enviar(
                {
                    "jsonrpc": "2.0",
                    "id": identificador,
                    "method": "session/set_config_option",
                    "params": {
                        "sessionId": id_sesion,
                        "configId": id_opcion,
                        "value": valor,
                    },
                }
            )
            actualizacion = await esperar_respuesta(identificador, "session/set_config_option")
            nuevas_opciones = actualizacion.get("configOptions")
            if not isinstance(nuevas_opciones, list):
                raise ErrorProveedor("Kiro no confirmó el cambio de configuración solicitado.")
            confirmacion = next(
                (
                    elemento.get("currentValue")
                    for elemento in nuevas_opciones
                    if isinstance(elemento, dict) and elemento.get("id") == id_opcion
                ),
                None,
            )
            if confirmacion != valor:
                raise ErrorProveedor("Kiro no aplicó la configuración experimental solicitada.")
            return nuevas_opciones

        try:
            await enviar(
                {
                    "jsonrpc": "2.0",
                    "id": identificador,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": 1,
                        "clientInfo": {"name": "hermes-estudios", "version": "1"},
                        "clientCapabilities": {},
                    },
                }
            )
            await esperar_respuesta(identificador, "initialize")
            identificador += 1
            ajustes_kiro: dict[str, str] = {
                "modeId": "vibe",
                "modelId": seleccion.modelo,
            }
            if seleccion.esfuerzo:
                ajustes_kiro["effortLevel"] = seleccion.esfuerzo
            await enviar(
                {
                    "jsonrpc": "2.0",
                    "id": identificador,
                    "method": "session/new",
                    "params": {
                        "cwd": directorio,
                        "mcpServers": [servidor_mcp],
                        "_meta": {"kiro": ajustes_kiro},
                    },
                }
            )
            sesion = await esperar_respuesta(identificador, "session/new")
            id_sesion = sesion.get("sessionId")
            if not isinstance(id_sesion, str) or not id_sesion:
                raise ErrorProveedor("Kiro ACP no creó una sesión válida.")
            opciones_configuracion = sesion.get("configOptions") or []
            if kiro:
                opciones_configuracion = await fijar_opcion(
                    "model", seleccion.modelo, opciones_configuracion
                )
                if seleccion.esfuerzo:
                    await fijar_opcion("effortLevel", seleccion.esfuerzo, opciones_configuracion)
            else:
                modelos_disponibles = {
                    m.get("modelId") for m in sesion.get("models", {}).get("availableModels", [])
                }
                if modelo_acp not in modelos_disponibles:
                    raise ErrorProveedor("AGY no anuncia el modelo y esfuerzo seleccionados.")
                identificador += 1
                await enviar(
                    {
                        "jsonrpc": "2.0",
                        "id": identificador,
                        "method": "session/set_model",
                        "params": {"sessionId": id_sesion, "modelId": modelo_acp},
                    }
                )
                await esperar_respuesta(identificador, "session/set_config_option")
            identificador += 1
            await enviar(
                {
                    "jsonrpc": "2.0",
                    "id": identificador,
                    "method": "session/prompt",
                    "params": {
                        "sessionId": id_sesion,
                        "prompt": [{"type": "text", "text": prompt}],
                    },
                }
            )
            cierre = await esperar_respuesta(identificador, "session/prompt")
            eventos.append(cierre)
            stdout = b"\n".join(
                json.dumps(evento, ensure_ascii=False).encode() for evento in eventos
            )
            try:
                mensaje, uso, _texto = _respuesta_cli("kiro", stdout)
            except ErrorProveedor:
                if not registro_acciones.exists():
                    raise
                mensaje, uso = {"role": "assistant", "content": ""}, _uso_cli(eventos)
            if registro_acciones.exists():
                acciones = [
                    json.loads(linea) for linea in registro_acciones.read_text().splitlines()
                ]
                if acciones:
                    mensaje = {
                        "role": "assistant",
                        "content": mensaje.get("content"),
                        "tool_calls": [
                            {
                                "id": "mcp-" + uuid.uuid4().hex,
                                "type": "function",
                                "function": {
                                    "name": a["nombre"],
                                    "arguments": json.dumps(a["argumentos"]),
                                },
                            }
                            for a in acciones
                        ],
                    }
            return RespuestaModelo(
                mensaje=mensaje,
                uso=uso,
                segundos=perf_counter() - inicio,
                modelo_informado=modelo_acp,
            )
        finally:
            if proceso.stdin:
                proceso.stdin.close()
            await terminar_proceso(proceso)
            if not tarea_stderr.done():
                tarea_stderr.cancel()
                await asyncio.gather(tarea_stderr, return_exceptions=True)
