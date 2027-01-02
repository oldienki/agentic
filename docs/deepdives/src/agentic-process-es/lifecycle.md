# Ciclo de vida y conexión

<!-- slide: lifecycle.md#1 -->

**Alex:** Recorramos las cuatro etapas. ¿Cómo pasa una idea a ser código integrado?

**Maya:** La primera etapa es un sketch barato para explorar dirección y trazar la hoja de ruta, nunca se ejecuta directo. La segunda fija un corte concreto en un proposal autocontenido. La tercera es la validación contra el código vivo, sellando una huella SHA256.

**Sam:** ¿Para qué sellar con SHA256 si ya revisamos la especificación?

**Maya:** Porque a menudo entran otros commits mientras el proposal espera. El linter detecta la deriva automáticamente y exige revalidar antes de escribir código. La cuarta etapa ejecuta atómicamente y cierra sincronizando la arquitectura.

<!-- slide: lifecycle.md#2 -->

**Sam:** Tiene sentido para un subsistema nuevo. ¿Pero qué pasa si solo corrijo una errata o un fallo de cinco líneas?

**Alex:** Ahí entra el rigor proporcional.

**Maya:** Las erratas, mejoras de documentación y arreglos locales de hasta diez líneas siguen el camino trivial: confirmación del usuario, test de regresión, puerta rápida y un commit, sin proposal ni plan.

**Sam:** ¿Salvo que esas cinco líneas toquen autenticación o un bloqueo compartido?

**Maya:** Justo ahí entra Risk Override: cualquier cambio en seguridad, APIs públicas, esquemas, concurrencia o infraestructura se eleva automáticamente a un plan estándar completo.

<!-- slide: setup.md#1 -->

**Alex:** ¿Qué tan complejo es conectarlo a un repositorio existente?

**Maya:** Un único comando idempotente enlaza el enrutador principal, registra todos los skills y crea las notas del proyecto. Nunca bifurcas las reglas genéricas del marco: las particularidades del repositorio viven limpiamente aparte en las notas locales.
