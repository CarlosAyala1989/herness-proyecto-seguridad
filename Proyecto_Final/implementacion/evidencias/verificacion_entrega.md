# Verificación de la entrega — 12 de diciembre de 2026

Comprobación local de la web y del material de `Proyecto_Final/implementacion/`.
El código de la aplicación, los instaladores y las pruebas originales no se
modificaron para preparar esta entrega.

## Web

- Curso mostrado: **Seguridad de TI**.
- Ciclo académico mostrado: **X (Decimo)**.
- Revisión con Playwright en escritorio (1630 × 918) y móvil (390 × 844).
- El ancho del documento coincide con el viewport en ambos tamaños; no se
  observó desbordamiento horizontal de la página.
- [Captura de escritorio](web_escritorio.png).
- [Captura de la sección del equipo en móvil](web_movil.png).

## Material de implementación

- Existen `codigo/`, `scripts/`, `configuraciones/` y `evidencias/`, con contenido.
- Las **259 copias** del [manifiesto](../manifiesto_fuentes.csv) coinciden byte a
  byte con sus fuentes y con las sumas SHA-256 registradas.
- Se comprobó la existencia de los destinos locales de los enlaces de los
  índices redactados para la entrega.
- `bash -n` aprobó ambos instaladores copiados, sin ejecutarlos.
- El enlace de video original se conservó al normalizar `Evidencias/` a `evidencias/`.

## Estilo y pruebas

| Comprobación desde la raíz del repositorio | Resultado | Salida |
| --- | --- | --- |
| `.venv/bin/ruff check aplicacion migraciones pruebas` | Aprobada. | [ruff_check.txt](ruff_check.txt) |
| `.venv/bin/ruff format --check aplicacion migraciones pruebas` | Aprobada; 207 archivos ya formateados. | [ruff_format.txt](ruff_format.txt) |
| `.venv/bin/pytest --cov=aplicacion --cov-report=term-missing` | 487 aprobadas, 4 fallidas, 26 de integración deseleccionadas; cobertura de 60 %. | [pytest_cobertura.txt](pytest_cobertura.txt) |

La suite se ejecutó con Telegram, Slack, IA, monitoreo y tareas deshabilitados
mediante variables de entorno, tokens vacíos, propietario Telegram vacío e
IDs adicionales `[]`. No se modificó el `.env` local. El primer arranque de
pytest se detuvo por la combinación de propietario vacío e IDs adicionales
locales; se repitió con los IDs adicionales también vacíos.

Los cuatro fallos están en `pruebas/unitarias/test_instalador.py`:

- `test_genera_secretos_privados_y_conserva_configuracion_al_repetir`.
- `test_token_no_se_imprime_y_se_reintenta_formato_invalido`.
- `test_configura_credenciales_propias_de_ambos_canales`.
- `test_configuracion_invalida_no_reemplaza_env_existente`.

En los cuatro casos, el asistente de instalación pasa el valor `[]` de la
configuración como cadena al campo `ids_adicionales_telegram`, que exige una
tupla. El fallo pertenece a los archivos originales sin cambios y también
afecta a la instantánea entregada. No se presenta la suite como aprobada ni
se incluye una corrección del instalador en esta actualización documental.

No se ejecutaron pruebas de integración, ensayos de investigación, conexiones
SSH remotas ni reparaciones de servidores. Los reportes históricos incluidos
conservan su propio alcance y no se consideran resultados nuevos.
