# Figura 06. Secuencia: reinicio de servicio y auditoría

```mermaid
sequenceDiagram
  actor O as Administrador local
  participant V as rutas.acciones.ejecutar_accion
  participant AU as UsuarioActual / comprobar_permiso_usuario
  participant H as gestor_acciones.ejecutar_accion_servidor
  participant DB as MariaDB
  participant AD as Adaptador Linux o Windows
  participant SSH as transporte_ssh.ejecutar_comando_controlado
  participant S as Servidor registrado
  O->>V: POST /api/v1/servidores/{id_servidor}/acciones/reiniciar_servicio
  V->>AU: Autenticar HTTP Basic
  AU->>DB: SELECT usuarios, roles y permisos
  AU-->>V: Usuario activo
  V->>H: Solicitud con nombre_servicio y confirmar=true
  H->>AU: comprobar_permiso_usuario(gestionar_servicios)
  H->>DB: SELECT servidores por id
  H->>H: validar activo, parámetros, permisos adicionales y confirmación
  alt Rechazo controlado
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>V: ErrorHermes
  else Acción autorizada
    H->>AD: preparar_accion(reiniciar_servicio, parametros)
    AD-->>H: comando normalizado para SO
    H->>SSH: ejecutar_comando_controlado
    SSH->>S: SSH verificado, ejecutar comando
    S-->>SSH: salida y código
    SSH-->>H: resultado remoto
    H->>AD: interpretar_accion
    H->>SSH: cerrar()
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>V: ResultadoAccionRespuesta
  end
  V-->>O: Resultado o error
```

El ejemplo usa la ruta real del motor y la acción reiniciar_servicio. El gestor verifica el permiso gestionar_servicios, el estado del destino, parámetros y confirmación antes del transporte. Linux usa systemctl y Windows Server PowerShell. El resultado normalizado determina el estado de respuesta y de auditoría. La llamada SSH y el commit no constituyen una transacción distribuida. El recorrido equivalente de Telegram/Slack delega al mismo gestor, pero confirma con desafío de un solo uso.
