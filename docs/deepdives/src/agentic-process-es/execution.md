# Ejecución y compromisos

<!-- slide: execution.md#1 -->

**Blanca:** Una vez que el proposal validado entra en implementación, ¿qué mantiene disciplinado al agente tarea tras tarea?

**Alejandro:** Primero, cada rama de Git permite como máximo un plan local activo fuera del historial, de modo que una sesión nueva retoma justo donde quedó sin ensuciar commits. Segundo, cada tarea ejecutable exige cobertura Triad — caso feliz, bordes y casos negativos — verificada en puertas escalonadas hasta la compilación completa.

**Blanca:** ¿Y si un arreglo falla dos veces seguidas?

**Alejandro:** Salta el circuit breaker: detiene la ejecución, marca la tarea como bloqueada y devuelve el control al desarrollador. Además, los fallos de entorno se clasifican aparte para no gastar los dos reintentos de implementación.

<!-- slide: execution.md#2 -->

**Blanca:** Antes mencionaste la ceguera de la autorrevisión. ¿Cómo la resuelve la fase cinco?

**Alejandro:** En lugar de pedir a un solo paso que apruebe su propio parche, la revisión se divide en roles especialistas — seguridad, concurrencia, arquitectura de sistemas y seguridad de procesos — incluso con subagentes en paralelo y contexto limpio. En ejecuciones reales detectó huecos sutiles de saneamiento antes de archivar.

<!-- slide: tradeoffs.md#1 -->

**Blanca:** Para cerrar, Alejandro: ¿cuál es el compromiso honesto de adoptar este flujo?

**Alejandro:** Inviertes unos minutos al inicio validando especificaciones y evitando enlaces a proposals temporales desde la documentación permanente, Blanca. A cambio, nunca hay enlaces rotos, las sesiones se retoman sin fricción y la misma disciplina escala a artículos, slidecasts multilingües, audio local y análisis de binarios.

**Blanca:** Claro, práctico y repetible. ¡Gracias Alejandro, y gracias a todos por escuchar!
