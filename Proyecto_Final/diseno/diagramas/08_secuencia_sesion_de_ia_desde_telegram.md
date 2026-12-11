# Figura 08. Secuencia: sesión de IA desde Telegram

```mermaid
sequenceDiagram
  actor O as Operador Telegram autorizado
  participant T as InterfazIATelegram
  participant GT as GestorTelegram.registrar_ia
  participant DB as MariaDB
  participant S as SesionHerramientasIA
  participant IA as IALocal.ejecutar
  participant H as gestor_acciones.ejecutar_accion_servidor
  participant SSH as AsyncSSH
  O->>T: /ia, selección de CLI, modelo y esfuerzo
  T->>GT: registrar_ia(autorizacion)
  GT->>DB: SELECT identidad vinculada, usuario, roles, INSERT auditoría, COMMIT
  GT-->>T: Cuenta propietaria con rol administrador
  T->>S: Abrir sesión efímera con socket y token
  T->>IA: ejecutar(modelo, esfuerzo, instruccion)
  loop Cada herramienta autorizada
    IA->>S: Solicitud local por socket Unix
    S->>DB: Revalidar vínculo, usuario y permisos
    S->>H: Acción normalizada o script confirmado
    H->>SSH: Conexión verificada / ejecución
    SSH-->>H: Resultado real
    H->>DB: INSERT registros_auditoria, COMMIT
    H-->>S: Resultado normalizado
    S-->>IA: JSON
  end
  alt ErrorIALocal
    IA-->>T: Error
  else Respuesta del CLI
    IA-->>T: Respuesta
  end
  T->>S: Cerrar sesión y conexiones
  T->>GT: registrar_ia(estado, modelo, esfuerzo, proveedor)
  GT->>DB: Reautorizar, INSERT registros_auditoria, COMMIT
  T-->>O: Mensaje o documento Markdown
```

El menú /ia selecciona un único perfil por tarea. GestorTelegram revalida la cuenta propietaria y rol administrador; los IDs adicionales configurados comparten el vínculo. SesionHerramientasIA comprueba token y autorización por llamada, reutiliza SSH y cierra recursos. El error del CLI se comunica al chat con acceso vigente. Esta secuencia no representa un traspaso automático entre modelos ni verificación independiente general de todas las respuestas.
