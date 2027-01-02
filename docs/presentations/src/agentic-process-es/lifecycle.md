<!-- _class: compact -->
<span class="badge">El ciclo del ingeniero</span>

# De 7 pasos personales a un solo ciclo

```mermaid
flowchart LR
    Idea["Idea"] --> S1["1. Sketch<br/>Visión y cortes"]
    S1 -->|"Corte"| S2["2. Proposal<br/>Contrato"]
    S1 -.->|"Dudas"| R["Research<br/>Mundo real"]
    S2 -.->|"Hechos / Bench"| R
    R -.->|"Veredicto"| S2
    S2 --> S3["3. Validation<br/>Auditoría real"]
    S3 -->|"Ajustes"| S2
    S3 -->|"Limpio"| S4["4. Workflow + Review<br/>Plan, tests, revisión"]
    S4 --> Sync["Sincronizar<br/>Arch y Sketch"]
```

- **Lidera el humano (pasos 1–4):** borrador `Sketch`, elegir corte, validar hechos con `Research`, cerrar `Proposal`
- **Auditoría previa (paso 5):** `Validation` contrasta la especificación contra el código vivo sin editar nada
- **Autónomo (pasos 6–7):** `Workflow` programa, ejecuta tests del proyecto, hace commits y pasa `Review`
- **Retroalimentación:** cada corte actualiza `ARCHITECTURE.md` y refina los cortes futuros del `Sketch`

<!--
El framework replica el flujo real de un ingeniero en siete pasos: esbozar la idea, elegir un corte pequeño, investigar opciones reales, formalizar cambios, comprobar viabilidad, implementar y verificar con las herramientas del proyecto.
-->
