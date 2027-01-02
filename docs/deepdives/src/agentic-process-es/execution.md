# Ejecución y compromisos

<!-- slide: execution.md#1 -->

**Alex:** Entremos en la implementación. ¿Qué impide que un agente dé vueltas durante una hora?

**Maya:** Cada rama permite solo un plan local activo fuera de Git. Cada tarea exige cobertura Triad — caso feliz, bordes y casos negativos — verificada por puertas escalonadas desde pruebas rápidas hasta la compilación completa.

**Sam:** ¿Y si un arreglo vuelve a fallar dos veces seguidas?

**Maya:** Salta el circuit breaker: la tarea pasa a bloqueada y el control vuelve al desarrollador. Además, los fallos del entorno se clasifican aparte para no consumir el presupuesto de dos reintentos.

<!-- slide: execution.md#2 -->

**Alex:** Antes mencionaron la ceguera de la autorrevisión. ¿Cómo la resuelve la fase cinco?

**Maya:** En lugar de una revisión genérica, el cambio pasa por roles especialistas — seguridad, concurrencia, arquitectura y seguridad de procesos — incluso con subagentes en paralelo y contexto limpio. En pruebas reales detectó huecos sutiles de saneamiento antes de archivar.

<!-- slide: tradeoffs.md#1 -->

**Sam:** En resumen honesto, ¿cuál es el compromiso real?

**Maya:** Pagas un pequeño coste inicial por validar especificaciones y mantener los proposals temporales fuera de la documentación permanente para evitar enlaces rotos. A cambio, las sesiones se retoman sin fricción y la misma disciplina escala a artículos, slidecasts multilingües, audio local y análisis de binarios.

**Alex:** Claro, práctico y repetible. ¡Gracias Maya y Sam, y gracias por escuchar!
