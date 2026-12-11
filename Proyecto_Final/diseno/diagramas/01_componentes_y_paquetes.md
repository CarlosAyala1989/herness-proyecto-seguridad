# Figura 01. Componentes y paquetes

```mermaid
flowchart TB
  subgraph canales[Interfaces de entrada]
    T[Telegram: interfaces/telegram]
    SL[Slack: interfaces/slack]
    C[CLI hermes: comandos/hermes.py]
    H[FastAPI: principal.py y rutas]
  end
  subgraph nucleo[Hermes 0.14.1 - servicios de aplicación]
    G[gestor_mensajeria y gestores de negocio]
    ACL[seguridad/autenticacion.py]
    R[acciones/registro.py y esquemas]
    A[gestor_acciones y gestor_acciones_multiples]
    M[monitoreo/motor.py]
    TA[tareas/motor.py]
    I[ia_local.py y sesion_ia.py]
    D[base_datos.py y modelos SQLAlchemy]
    AUD[servicios/auditoria.py]
    AD[adaptadores/linux.py y windows.py]
    SSH[conexiones/transporte_ssh.py - AsyncSSH]
  end
  DB[(MariaDB 11.8.9)]
  REM[Servidores registrados]
  IA[Codex CLI / Antigravity CLI / Kiro CLI]
  WEB[GitHub Pages: index.html y estilos.css]
  VIS[Visitante web]
  T --> G
  SL --> G
  C --> H
  H --> G
  H --> A
  G --> A
  G --> ACL
  A --> ACL
  A --> R
  A --> AD
  G --> D
  ACL --> D
  A --> AUD --> D
  M --> D
  M --> AD
  TA --> A
  T --> I
  I <--> IA
  I --> G
  AD --> SSH --> REM
  D --> DB
  VIS --> WEB
```

Los canales importan los mismos servicios de aplicación; FastAPI expone rutas HTTP y no actúa como salto obligatorio para los bots o trabajadores. El CLI dispone de cliente HTTP y modo de sesión IA local. Los adaptadores traducen contratos a comandos de sistema y AsyncSSH verifica y transporta la operación. SQLAlchemy/asyncmy conectan con MariaDB; Pydantic valida contratos y Alembic versiona el esquema. La web estática representa documentación pública y no llama al plano administrativo.
