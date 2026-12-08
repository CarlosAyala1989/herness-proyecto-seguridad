# Investigación de tokens en Kiro — 7 de diciembre de 2026

## Conclusión

Hay alternativas para medir o estimar tokens, pero no se ha verificado un método que devuelva
los tokens reales de entrada/salida de las solicitudes actuales de esta cuenta de Kiro CLI.
Los créditos sí se observan. La ausencia de tokens en ACP no demuestra que el servicio no
los calcule internamente.

## Evidencia local

- Kiro CLI 3.9.0; prueba previa con Claude Haiku 4.5, sin VPS.
- Uso reportado: 0.06493136756218906 créditos. Entrada, salida y total no disponibles.
- La recuperación de esa sesión por `session/list` y `session/load`, sin nueva inferencia,
  devuelve los mismos créditos en `turn_completion` y `session_usage`, sin tokens consumidos.
- El desglose `context_usage` contiene valores llamados `tokens`; describe el contexto y no
  constituye un contador completo del consumo por solicitud. No se suman sus snapshots.
- Se inspeccionó `tui.js` y la copia instalada de `@kiro/agent/dist/server/acp-server.js`
  del runtime 3.8.2. Hay esquemas opcionales para tokens. El normalizador
  `parseBedrockChunkEvent` examinado procesa `metadataEvent` para extraer la razón de
  terminación, sin trasladar `tokenUsage` a sus eventos normalizados. Esto identifica un
  punto candidato de instrumentación; no prueba que el backend haya enviado esos datos.
- No se modificó Kiro ni Hermes ni se instalaron proxies durante esta investigación.

Evidencia privada: `.secretos/estudios/prueba_tokens_kiro_local_20261207T235016Z.json` y
`.secretos/estudios/investigacion_tokens_kiro_replay.json`.

## Vías disponibles

| Vía | Qué puede aportar | Estado o limitación |
| --- | --- | --- |
| ACP, historial y `/usage` | Créditos y métricas de contexto/sesión | En la prueba local no aparecen tokens consumidos |
| OpenTelemetry empresarial | Uso por usuario/modelo, créditos, solicitudes y tiempos | La documentación revisada no enumera tokens de entrada/salida |
| Instrumentación local del motor o del transporte | Capturar `metadataEvent.tokenUsage` antes de su normalización, si llega | No oficial; requiere una prueba aislada y evidencia de campos reales; no se ha validado en esta cuenta |
| Gateway no oficial | Adaptar la respuesta del servicio y exponer `usage` | Puede devolver estimaciones en lugar de conteos reales; debe conservar la procedencia por campo |
| Tokenizador local | Contar el texto de entrada y salida observado | Estimación del consumo total si faltan prompts internos, razonamiento, caché u otras solicitudes del motor |
| API directa del proveedor o Bedrock | Contadores `usage` reportados por el servicio para los modelos disponibles | Cambia la vía de acceso y posiblemente la versión/configuración; no sustituir modelos del experimento silenciosamente |

## Fuentes y alcance de sus afirmaciones

1. [Solicitud oficial de tokens por ACP, #9992](https://github.com/kirodotdev/Kiro/issues/9992).
   Se mantiene abierta y el equipo la identifica como solicitud de funcionalidad. Las
   afirmaciones del autor sobre versiones antiguas no verifican el comportamiento actual.
2. [Migración ACP V3](https://kiro.dev/docs/cli/v3/acp-migration/).
   Documenta capacidades, `turn_completion`, metering y lectura de sesiones por protocolo.
3. [Comandos de Kiro](https://kiro.dev/docs/reference/slash-commands/).
   `/usage` se describe como información de facturación/créditos; `/context` es contexto.
4. [Métricas OTLP](https://kiro.dev/docs/enterprise/monitor-and-track/user-activity/opentelemetry/)
   y [eventos en tiempo real](https://kiro.dev/docs/enterprise/monitor-and-track/user-activity/real-time-events/).
   Las tablas revisadas enumeran créditos, mensajes, herramientas y tiempos, sin contadores
   de tokens por solicitud.
5. [dsh-kiro: token accounting](https://github.com/dat-lequoc/dsh-kiro#token-accounting).
   Su autor distingue `tokenUsage` opcional de aproximaciones por contexto y caracteres, y
   declara no haber recibido ese campo en las solicitudes observadas de su propia cuenta.
6. [kiro2api: API](https://github.com/xwteam/kiro2api/blob/main/docs/en/API.md).
   Declara que utiliza estimaciones cuando no hay metering de tokens del upstream.
7. [Amazon Bedrock Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html)
   y [Claude: token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting).
   Documentan contadores de uso para las solicitudes realizadas a esas API.

## Aplicación al experimento

Conservar tres magnitudes distintas: tokens reportados por el proveedor, tokens estimados
localmente y créditos reportados por Kiro. Cada estimación debe identificar tokenizador,
versión y contenido incluido. No convertir el porcentaje de contexto ni los créditos en un
supuesto consumo exacto. Para obtener conteos reales sin cambiar la vía Kiro, la siguiente
prueba técnica sería instrumentar localmente el evento anterior a la normalización y
comprobar si el servicio entrega `tokenUsage`; su resultado puede seguir siendo ausente.
