# Workflow, revisión y uso diario

<!-- slide: execution.md#1 -->

**Blanca:** Llegamos a la etapa cuatro, la ejecución autónoma. ¿Cómo mantiene el rumbo el agente en tareas largas o tras un reinicio de contexto?

**Alejandro:** Guardando el estado en disco. El agente crea un único plan local activo por rama fuera de Git, separando las especificaciones fijas del registro vivo de progreso para que cualquier sesión nueva retome exactamente donde quedó. Cada tarea de código aplica la tríada de pruebas — camino feliz, casos límite y casos negativos — pasa las puertas reales del proyecto desde Fast hasta Dependency y Final según las notas de pruebas, y crea un commit atómico.

**Blanca:** ¿Y qué impide que el agente quede atrapado arreglando un test roto sin parar?

**Alejandro:** Un freno automático estricto, el Circuit Breaker, Blanca. Primero clasifica el fallo: un baseline ya roto, un fallo de entorno, de dependencia o un test inestable nunca gastan intentos. Solo cuentan errores de implementación, y tras dos intentos fallidos seguidos el agente debe detenerse, marcar el plan bloqueado, dejar evidencia y llamar al humano.

<!-- slide: execution.md#2 -->

**Blanca:** Cuando terminan las tareas, el agente aún no cierra: entra la fase cinco de revisión. ¿Por qué no pedirle simplemente que revise su propio diff?

**Alejandro:** Porque una autorrevisión en una pasada arrastra el sesgo del autor. La revisión corre en tres fases: divide el diff por roles del lenguaje — concurrencia, código inseguro, procesos o arquitectura — aplica cada checklist aparte y sintetiza un informe final. Dos advertencias de distintos roles en la misma zona escalan a crítico, y los subagentes paralelos revisan en contexto limpio. Las correcciones pasan un ciclo corto de hasta dos vueltas antes del cierre y la sincronización.

<!-- slide: practice.md#1 -->

**Blanca:** Seamos sinceros, Alejandro: nadie quiere escribir cuatro documentos para corregir una errata de cinco líneas. ¿Cómo escala esto en el día a día?

**Alejandro:** Pagas solo el rigor necesario. Erratas o arreglos de hasta diez líneas en un archivo usan Trivial Path: confirmar, test de regresión, puerta rápida y un commit. Cambios locales de hasta cincuenta líneas usan un plan Minor, y lo grande empieza en Sketch o Proposal. La clave es Risk Override: tocar seguridad, APIs públicas, esquemas de base de datos, concurrencia o despliegue sube incluso un cambio mínimo a un plan Standard completo.

<!-- slide: practice.md#2 -->

**Blanca:** ¿Y cuánto cuesta adoptar esto en un repositorio que ya existe?

**Alejandro:** Un comando bootstrap idempotente enlaza el enrutador, registra los skills y crea la carpeta local de planes sin tocar las reglas genéricas de agentic. Los comandos y pruebas propios viven en las notas del proyecto. Hay compromisos reales: especificar toma minutos, los planes locales no van a Git y la documentación no enlaza propuestas. Pero llevar el esfuerzo humano a elegir cortes, verificar la realidad y cerrar contratos hace que programar con IA sea predecible.

**Blanca:** Gracias, Alejandro — así todo el ciclo tiene completo sentido.
