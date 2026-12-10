# Producto

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Administradores que instalan y operan Hermes en infraestructura propia para gestionar servidores Linux y Windows Server.

## Product Purpose

Hermes permite administrar de forma remota los servidores registrados por el operador desde Telegram, Slack, la API local y la CLI. El éxito consiste en ejecutar las operaciones necesarias con permisos explícitos y un registro persistente de resultados.

## Positioning

Cada operador aloja su propia instancia de Hermes y conserva el control de su configuración, canales y base de datos. Telegram y Slack comparten un backend que aplica identidad, permisos, confirmaciones y auditoría antes de operar por SSH en los servidores registrados.

## Operating Context

Hermes se instala en un servidor o VPS administrado por su operador. La documentación ofrece instalación en Ubuntu y Debian, con Python 3.12 y MariaDB. Telegram usa sondeo saliente y Slack usa Socket Mode; ambos evitan publicar webhooks de Hermes. Los servidores administrados se registran y se alcanzan mediante SSH verificado.

## Capabilities and Constraints

El inventario y los grupos son persistentes. Las capacidades documentadas incluyen diagnóstico, operaciones de servicios, cuentas locales, monitoreo y alertas, tareas programadas, transferencias SFTP y despliegues con verificación y reversión. Un catálogo define las acciones y sus parámetros; Hermes identifica al operador, comprueba permisos, solicita confirmación para cambios sensibles y guarda la auditoría. Los adaptadores cubren Linux y Windows Server. La web pública es una página informativa del proyecto, no el panel de administración. La seguridad se demuestra describiendo esos controles, sin prometer que el producto elimina todo riesgo.

## Brand Commitments

El producto se llama Hermes. La comunicación pública está en español y debe describirlo como software de administración remota autohospedado. Para la portada pública, usar una presentación convencional de producto de software con tema claro único y acento azul; no ofrecer ni activar tema oscuro. La página informa y deriva a la instalación, pero no debe insinuar que Hermes incluye un panel web de administración. Como referencias de claridad y acabado para software de infraestructura se eligieron Portainer, Coolify y Ansible; no se heredan sus paletas oscuras ni sus funciones.

## Evidence on Hand

El repositorio contiene el código, README, guías de arquitectura e instalación y pruebas locales. No hay testimonios, métricas de clientes ni casos de despliegue público que deban presentarse como evidencia.

## Product Principles

- Cada operador conserva su propia instancia y sus datos.
- Telegram y Slack reutilizan los mismos servicios y reglas de autorización.
- Las operaciones administrativas tienen límites explícitos y auditoría persistente.
- Linux y Windows Server se atienden mediante adaptadores detrás de contratos comunes.
