# Proyecto final — Hermes

**Curso:** Seguridad de TI · **Ciclo académico:** X (Decimo)

Hermes es una plataforma autohospedada para administrar servidores Linux y
Windows Server desde Telegram, Slack y una CLI. Su backend en Python 3.12 y
FastAPI centraliza el inventario, los permisos, las confirmaciones y la auditoría;
MariaDB conserva los datos y AsyncSSH proporciona el transporte remoto.

El proyecto integra diagnóstico, gestión de servicios y cuentas, transferencias
SFTP, despliegues con reversión, alertas y tareas programadas. También incorpora
asistencia de IA y un protocolo de investigación sobre la resolución de
incidentes con verificación independiente. La versión incluida es **0.14.1**.

Esta carpeta reúne el material académico y técnico para revisar el problema,
la investigación, el diseño, la implementación y el uso de Hermes.

## Contenido de la entrega

| Carpeta | Contenido |
| --- | --- |
| [diseno/](diseno/) | Arquitectura en Markdown, Word y PDF; diagramas Mermaid y de clases; requisitos, permisos, diccionario de datos y trazabilidad; plan de pruebas y ficha de metodología y métricas. |
| [implementacion/](implementacion/) | Código fuente, migraciones y pruebas; instaladores; configuraciones de ejemplo; reportes de validación, video y evidencia de esta entrega. Incluye un manifiesto de procedencia con SHA-256. |
| [investigacion/](investigacion/) | Artículo sobre resiliencia agéntica, matriz de revisión bibliográfica, referencias en PDF y documentos de revisión del artículo. |
| [manuales/](manuales/) | Guía técnica, manual de usuario de Hermes 0.14.1, entrega de materiales y archivo ZIP de documentación. |
| [presentacion/](presentacion/) | Presentación en PowerPoint sobre resiliencia agéntica en la administración remota de infraestructura TIC. |

## Recorrido de revisión

1. Consultar el [artículo de investigación](investigacion/Articulos/Resiliencia_agentica_Hermes_IMRyD.pdf)
   y la [matriz bibliográfica](investigacion/matriz_revision.xlsx).
2. Revisar la [arquitectura](diseno/arquitectura/Hermes_Arquitectura.md), los
   [diagramas](diseno/diagramas/Diagramas_Mermaid.md) y los
   [requerimientos](diseno/requerimientos/).
3. Examinar la [implementación](implementacion/README.md), su código y las
   evidencias con sus fechas y alcances.
4. Utilizar los [manuales](manuales/) para la instalación y operación, y la
   [presentación](presentacion/) para la exposición del proyecto.

## Ejecutar y verificar Hermes

El [README principal](../README.md) y la
[guía de instalación local](../documentacion/instalacion_local.md) explican los
requisitos, la preparación del entorno, MariaDB y las migraciones. El código
de desarrollo está en la raíz del repositorio; `implementacion/codigo/` conserva
una copia del backend y sus recursos de instalación para la entrega.

Desde la raíz del repositorio, con las dependencias de desarrollo instaladas:

```bash
.venv/bin/ruff check aplicacion migraciones pruebas
.venv/bin/ruff format --check aplicacion migraciones pruebas
.venv/bin/pytest --cov=aplicacion --cov-report=term-missing
```

Las pruebas de integración requieren infraestructura externa y una base
desechable migrada. Las evidencias distinguen pruebas simuladas, operaciones
reales y verificaciones pendientes; no acreditan por sí solas una validación
completa sobre Windows Server ni sobre todos los canales externos.

## Equipo

- Carlos Daniel Ayala Ramos
- Sebastian Nicolas Fuentes Avalos
- Gabriela Luzkalid Gutierrez Mamani
- Ahmed Akhtar Hasan Oviedo
- Mayra Fernando Chire Ramos

[Repositorio del proyecto](https://github.com/CarlosAyala1989/herness-proyecto-seguridad)
· [Sitio web](https://carlosayala1989.github.io/herness-proyecto-seguridad/)
