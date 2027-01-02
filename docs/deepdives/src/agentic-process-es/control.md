# Control, Research y validación

<!-- slide: control.md#1 -->

**Blanca:** Señalas Sketch y Proposal como los dos puntos clave de control humano. ¿Cómo evitas que se mezclen?

**Alejandro:** Sketch define solo la dirección: objetivos, no-objetivos, topología general y un roadmap ordenado de cortes candidatos. Nunca se ejecuta directamente, así que revisarlo cuando aprendes algo nuevo resulta barato. Proposal es lo contrario: cierra un único corte. El agente lee el código vivo y las guías del lenguaje primero, hace solo preguntas bloqueantes y redacta un contrato autocontenido con archivos, compromisos, invariantes y plan de pruebas.

**Blanca:** ¿Así que al aprobar el Proposal el humano suelta el volante?

**Alejandro:** Esa es exactamente la frontera de entrega, Blanca. Todo lo posterior está diseñado para que incluso una sesión nueva ejecute el corte sin adivinar tu intención.

<!-- slide: control.md#2 -->

**Blanca:** ¿Qué pasa cuando leer el código no responde una duda práctica, como si un algoritmo cumple su latencia o si cierta función del kernel funciona en hardware real?

**Alejandro:** Ahí entra Research bajo demanda. En vez de fiarse de la memoria del modelo, el agente sube una escalera de aislamiento: espacio de usuario local para APIs y benchmarks en modo release, namespaces de Linux o Docker para redes virtuales con veth y netem, o máquinas virtuales ligeras con QEMU y KVM cuando importan kconfig o el hardware.

**Blanca:** ¿Y esos experimentos no ensucian el código real del proyecto?

**Alejandro:** Jamás. Todo código desechable queda aislado en una carpeta local sin rastreo en Git. Antes de creer en cualquier métrica se ejecuta un control negativo, los percentiles se calculan con la utilidad de estadísticas, se guarda un informe con veredicto claro de viabilidad y se limpian contenedores y máquinas virtuales sin dejar residuos.

<!-- slide: validation.md#1 -->

**Blanca:** Aun con investigación y un buen Proposal, las especificaciones pueden quedar desfasadas o olvidar llamadores. ¿Cómo lo detecta la etapa tres, Validation, antes de tocar código?

**Alejandro:** Validation realiza una auditoría de solo lectura en tres frentes contra el código vivo. Comprueba archivos, símbolos, llamadores y toolchain; busca colisiones con otras propuestas o planes activos; y detecta riesgos de concurrencia, migración o pruebas. Al cerrar sella un registro con el commit verificado y una huella SHA256 del texto. Si nuevos commits tocan esos archivos, el linter marca la especificación como obsoleta antes de editar nada.
