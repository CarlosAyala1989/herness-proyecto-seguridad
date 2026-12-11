# Figura 02. Despliegue y topología documentada

```mermaid
flowchart LR
  subgraph clientes[Clientes de operación]
    U[Operador: cliente Telegram o Slack]
    L[Operador local: CLI o cliente HTTP]
  end
  TG[Telegram Bot API]
  SL[Slack API / Socket Mode]
  AI[Proveedores IA]
  subgraph control[Host controlador Linux - configuración de instalación]
    API[hermes-api.service: 127.0.0.1:8000]
    BOT[hermes-telegram.service / hermes-slack.service]
    JOB[hermes-monitoreo.service / hermes-tareas.service]
    CL[CLI de IA y socket Unix]
    subgraph docker[Docker - hermes-red]
      DB[(hermes-base-datos:3306)]
      VOL[(hermes-datos-mariadb)]
      DB --- VOL
    end
    API -->|TCP loopback 3378| DB
    BOT -->|TCP loopback 3378| DB
    JOB -->|TCP loopback 3378| DB
    BOT <--> CL
  end
  M[VPS-M / MAYRA - Linux]
  G[VPS-G / GABRIELA - Linux]
  U --> TG
  U --> SL
  L -->|HTTP local 8000| API
  BOT -->|HTTPS saliente 443| TG
  BOT -->|HTTPS / WSS saliente 443| SL
  CL -->|Conexión del proveedor| AI
  API -->|SSH/SFTP puerto inventario| M
  API -->|SSH/SFTP puerto inventario| G
  BOT -->|SSH/SFTP puerto inventario| M
  BOT -->|SSH/SFTP puerto inventario| G
  JOB -->|SSH puerto inventario| M
  JOB -->|SSH puerto inventario| G
  subgraph prueba[Entornos de evaluación F-01]
    LAB[Contenedores Debian: Nginx, Python, SQLite]
  end
  M -. casos 1-3 .-> LAB
  G -. casos 1-3 .-> LAB
  LOCAL[Laboratorio local] -. casos 4-24 .-> LAB
```

La vista física distingue la configuración de instalación definida por systemd y Compose de los destinos Linux acreditados en la validación del 2/12/2026. MariaDB se publica desde 127.0.0.1:3378 al puerto 3306 del contenedor; 8000 y 3378 son valores iniciales y el puerto remoto se obtiene de servidores.puerto_ssh (22 inicial). Las líneas de mensajería representan canales implementados, no una captura de servicios activos. El esquema no asigna el controlador a VPS-M ni VPS-G: el nombre del host controlador, IP, recursos físicos y puertos efectivos no constan en las fuentes de ejecución disponibles. F-01 distingue laboratorio remoto y local.
