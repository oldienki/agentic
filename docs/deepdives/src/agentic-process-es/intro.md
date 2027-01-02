# Por qué importa la estructura

<!-- slide: title -->

**Alex:** ¡Bienvenidos! Hoy analizamos el proceso de desarrollo agéntico: cómo transformar sesiones rápidas pero caóticas con IA en ingeniería repetible.

**Maya:** Encantada de estar aquí. La meta es sencilla: conservar la velocidad de los agentes sin sufrir regresiones sorpresa ni pérdida de contexto.

**Sam:** Un momento: en la portada todo proceso suena impecable. Yo vengo a preguntar dónde ahorra tiempo de verdad en lugar de añadir burocracia.

<!-- slide: problem.md#1 -->

**Alex:** Buena pregunta. Veamos primero por qué fallan las sesiones improvisadas con IA.

**Maya:** Se repiten cinco fallos: editar antes de acordar el alcance, perder decisiones tras reinicios de contexto y caer en bucles de parches que a veces debilitan los tests solo para pasar el build.

**Sam:** Y la autorrevisión en un solo paso es el peor problema. Pedirle al mismo modelo que apruebe su propio parche casi siempre deja pasar errores de frontera.

**Maya:** Exacto. Por eso el marco se apoya en tres pilares: compromiso progresivo, estado persistente en disco y barreras automáticas estrictas.
