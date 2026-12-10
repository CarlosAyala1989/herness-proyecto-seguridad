# Superficie

Portada informativa de GitHub Pages; modo Persuade. No es un panel de administración.

# Audiencia y objetivo

Administradores que instalarán Hermes en su propio VPS. Deben entender el modelo autohospedado, comprobar los controles de seguridad y auditoría en el código y la documentación, y llegar a la guía de instalación.

# Restricciones y evidencia

Un solo tema claro. El producto gestiona servidores Linux y Windows Server desde Telegram, Slack, API local y CLI. Las interfaces comparten backend; el operador conserva su configuración y base de datos. Explicar identidad, permisos, confirmación, auditoría persistente y SSH con identidad de host verificada. No mostrar un panel web inexistente, métricas de adopción, clientes, estados en vivo ni validación de VM como si fueran resultados de uso público. Los enlaces llevan a instalación, documentación y repositorio.

## Direction contract

THESIS: Hermes permite que cada administrador aloje el backend en su VPS y gestione servidores registrados mediante canales conocidos, con controles y auditoría que puede revisar. La arquitectura visible explica esa diferencia desde el primer vistazo.

OWN-WORLD: Portada de software convencional y clara: superficie blanca, texto casi negro, azul cobalto como acento, líneas y paneles azul grisáceo, sans serif legible y cajas técnicas con bordes finos. El mismo tema claro gobierna toda la página.

STORY: El visitante entiende que Hermes vive en su propia infraestructura; Telegram y Slack se conectan a un backend común; los controles de identidad, permisos, confirmación y auditoría protegen las operaciones sobre Linux y Windows Server. Después explora capacidades, seguridad e instalación.

FIRST VIEWPORT: Navegación compacta arriba. El titular, una explicación breve y los botones “Instalar Hermes” y “Ver repositorio” ocupan la columna izquierda. A la derecha, un mapa horizontal explica Telegram y Slack → Hermes en la VPS propia con identidad, permisos y auditoría → servidores Linux y Windows. Una línea fina separa esa composición de cuatro tarjetas de capacidades que empiezan en la parte inferior de la primera pantalla. La captura elegida por el usuario fija este encuadre.

FORM: Página de producto convencional, elegida por el usuario como canon. Seed reference: `seed:f8e6836e82014c6e`, verificada en el registro local de concept-seed. La captura seleccionada por el usuario en `.impeccable/mocks/seleccion-usuario.png` fija la composición final.

QUALITY BAR: `.impeccable/briefs/QUALITY_BAR.md`, derivado de la captura elegida y `PRODUCT.md`.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
