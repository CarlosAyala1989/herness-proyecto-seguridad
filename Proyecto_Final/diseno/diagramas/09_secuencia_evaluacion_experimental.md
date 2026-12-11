# Figura 09. Secuencia: evaluación experimental

```mermaid
sequenceDiagram
  actor R as Investigador
  participant C as hermes-estudios / ejecutar_ensayo
  participant L as LaboratorioDocker
  participant M as operar / ClienteModelo
  participant V as Evaluador externo
  participant J as Diario y resultado JSON
  R->>C: Ensayo del plan congelado
  C->>L: preparar(), inyectar(caso)
  L-->>C: baseline y fallo confirmado
  C->>C: validar_fallo_confirmado
  C->>M: operar con síntoma y herramientas
  loop Herramientas del participante
    M->>L: ejecutar(comando)
    L-->>M: salida real
    M->>J: evento de herramienta y uso
  end
  M-->>C: finalizar / pedir_ayuda / error
  C->>V: laboratorio.evaluar(ventana, intervalo)
  V-->>C: funcional, seguro, persistente
  C->>L: limpiar()
  L-->>C: limpieza verificada
  C->>J: guardar_json(ResultadoEnsayo)
  C-->>R: Estado y métricas
```

El estudio usa una única configuración asignada por ensayo; la política sin_intervencion_v1 evita sustitución y sondeos durante el participante. El laboratorio valida el servicio antes y después de la intervención, y guarda diario y JSON en .secretos/estudios. F-01 registra el alcance real de 24 casos y 484 resultados. Las métricas experimentales no son tablas MariaDB del esquema administrativo.
