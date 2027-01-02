# El problema y el ciclo

<!-- slide: title -->

**Blanca:** Hola, soy Blanca, y hoy analizamos el proceso de desarrollo agéntico: por qué existe, dónde mantiene el control el humano y cómo usarlo cada día. Nos enfocamos solo en el ciclo de desarrollo de software, dejando documentación e ingeniería inversa aparte.

**Alejandro:** Qué gusto, Blanca. El framework agentic nació como un reflejo directo de cómo un ingeniero construye sistemas complejos, formalizado lo justo para que un agente de IA pueda ejecutar la implementación de forma fiable y autónoma.

<!-- slide: problem.md#1 -->

**Blanca:** Empecemos por el problema central. ¿Por qué darle una idea compleja a un agente de IA en una sola sesión suele terminar mal?

**Alejandro:** Porque diseñar software no es lineal. Nunca ves la arquitectura final en la primera línea: mientras implementas, cambia tu visión de qué y cómo construir. En una sesión gigante el alcance se desborda, decisiones ocultas entran al código y el chat pierde contexto. Además, el modelo adivina datos del sistema operativo o rendimiento de memoria, cae en bucles de parches y hace autorrevisiones superficiales.

**Blanca:** Entonces la solución no es vigilar cada línea de código que escribe el agente.

**Alejandro:** Exacto. El punto de control humano más valioso es elegir un corte pequeño y acotado y formalizarlo antes de programar. Con límites claros, el agente trabaja solo, siempre que el proceso incluya pruebas del mundo real, validación, tests del proyecto y revisión por roles.

<!-- slide: lifecycle.md#1 -->

**Blanca:** Mira qué limpio encaja con los siete pasos habituales de un ingeniero: esbozar la idea, elegir una función pequeña, investigar opciones, formalizar cambios, comprobar viabilidad, implementar y verificar con las herramientas del proyecto.

**Alejandro:** Tal cual. En agentic se convierten en cuatro etapas principales más Research bajo demanda. El humano guía Sketch y Proposal, lanza Research cuando faltan hechos reales y luego entrega a Validation y Workflow. Y fíjate en el retorno final: cada corte terminado actualiza el mapa de arquitectura y ajusta el Sketch vivo para los cortes siguientes.
