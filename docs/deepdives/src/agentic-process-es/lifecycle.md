# Ciclo de vida y conexión

<!-- slide: lifecycle.md#1 -->

**Blanca:** La guía plantea cuatro etapas: sketch, proposal, validación e implementación, cerrando con la sincronización documental. Alejandro, ¿qué hace que la validación sea tan distinta de simplemente releer un documento?

**Alejandro:** Buena pregunta, Blanca. La validación contrasta cada archivo, función e invariante citado con el repositorio vivo, y luego el linter calcula una huella SHA256 del cuerpo del proposal. Si otro commit toca cualquiera de esos archivos antes de planificar, el linter marca la validación como obsoleta automáticamente.

**Blanca:** Así ningún agente empieza a programar sobre una especificación desfasada.

<!-- slide: lifecycle.md#2 -->

**Blanca:** Ahora bien, alguien podría pensar que esto es excesivo para un arreglo mínimo. La guía habla de rigor proporcional: ¿cómo decide cuánta estructura necesita cada cambio?

**Alejandro:** Divide el trabajo en tres niveles: Trivial, Minor y Standard. Erratas, mejoras de documentación y correcciones locales de hasta diez líneas usan el camino trivial: confirmar con el usuario, añadir un test de regresión, pasar la puerta rápida y hacer commit.

**Blanca:** ¿Y cuándo salta el freno de seguridad?

**Alejandro:** En cuanto un cambio toca una categoría de alto riesgo: autenticación, APIs públicas, esquemas, concurrencia o infraestructura. Risk Override promueve automáticamente incluso cinco líneas a un plan Standard completo.

<!-- slide: setup.md#1 -->

**Blanca:** ¿Cómo se integra todo esto en un repositorio que ya existe?

**Alejandro:** Un único comando idempotente enlaza el enrutador principal, registra todos los skills en los clientes locales, crea la carpeta local sin versionar para planes y genera las notas del proyecto. Nunca bifurcas las reglas genéricas del marco: los comandos y particularidades viven limpios en las notas locales.
