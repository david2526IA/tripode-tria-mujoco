# Simtorial de Tria y Gekko en MuJoCo

## Objetivo

Construir un tutorial práctico que permita a otra persona abrir el modelo, entender cómo se monta y cómo se mueve, reproducir las pruebas en MuJoCo y comparar el control programado con el aprendido. Cada capítulo termina con un resultado que pueda comprobarse siguiendo los mismos archivos y comandos.

## Punto de partida

| Parte | Ya disponible | Falta para el simtorial |
| --- | --- | --- |
| CAD y presentación | Tria en FreeCAD, STEP, STL y Blender. Montaje local de siete mallas de Snake84FOX con la variante Mano2. | Preparar las vistas por pieza y de conjunto. Explicar qué escalas, orígenes y ejes se ajustaron. |
| Modelo en MuJoCo | URDF y MJCF de Tria. URDF y dos MJCF locales con las mallas MakerWorld. Nueve actuadores, tres sensores de contacto y una postura inicial de apoyo. | Capturar la importación y el ajuste de un brazo. Mostrar la malla visual junto a sus colisiones simplificadas. |
| Locomoción | Un ciclo por modo en suelo plano. El continuo mantuvo tres apoyos y el alternado mantuvo al menos dos. Hay vídeos y datos. | Explicar la secuencia A → B → C, representar fuerzas y desplazamiento y preparar una grabación guiada del ciclo. |
| Rodadura | Prueba por gravedad con los brazos plegados desde el inicio. La rampa de 28° produjo unos 2,43 m de avance y 3,52 vueltas. | Grabar la preparación y hacer visible que la pendiente impulsa el movimiento. |
| Aprendizaje por refuerzo | Política tabular entrenada durante 140 episodios en Tria, con marcha fija como referencia. | Reproducir el entrenamiento, explicar observación, acción y recompensa, y mostrar el compromiso entre estabilidad y avance. |
| Producción | Renders, capturas del simulador, clips y registros de varias pruebas. | Grabar el escritorio y la voz, preparar guiones cortos, montar los capítulos, escribir una página índice y comprobar el paquete desde una carpeta limpia. |

## Etapa 0. Preparar el banco reproducible

**Cómo contribuye al objetivo.** Fija el punto de partida para que cada capítulo pueda repetirse desde los mismos archivos.

- Registrar el commit usado, las versiones y el sistema de ejecución. Separar lo que ya está exportado de lo que debe generarse durante la grabación. Conservar el hash del ZIP como referencia para quien use ese mismo archivo.
- Usar los puntos de entrada existentes y comprobar sus parámetros en el código. Para la simulación, usar `MjModel.from_xml_path`, `mj_resetDataKeyframe` y `mj_step` con los ejemplos del repositorio.
- Cierre comprobable. Inicio desde una carpeta limpia, cuatro pruebas en verde y una captura del visor en la postura `apoyo`. Registrar los comandos en un orden que pueda seguir otra persona.
- Material. [Guía de instalación y ejecución](../README.md) · [Arranque del simulador](../demo.py#L35) · [Pruebas existentes](../test_tria.py#L9)

## Etapa 1. Del CAD al ensamblaje visual

**Cómo contribuye al objetivo.** Explica de dónde salen las piezas y qué hay que hacer para montarlas alrededor de los ejes del robot.

- Dividir el capítulo en geometría original de Tria, preparación de una pieza de MakerWorld y ensamblaje completo. Mostrar la esfera, los hombros, los brazos y las manos en vistas de detalle. Incluir una comparación de un STL de partida y su posición en el ensamblaje.
- Explicar el paso de milímetros a metros y cómo se eligieron orígenes y ejes. Usar el CAD de Tria para enseñar edición de sólidos y los STL del autor para enseñar importación de mallas.
- Cierre comprobable. Una vista por pieza, una lámina de ejes y un render del conjunto con una escala conocida. El flujo con mallas de MakerWorld se genera localmente desde el ZIP del espectador y conserva la atribución.
- Material. [Geometría común](../design.py) · [Generador FreeCAD](../build_cad.py#L68) · [Ensamblaje Blender](../render_model.py#L55) · [Importador MakerWorld](../import_makerworld.py#L130)

## Etapa 2. Del ensamblaje al robot simulado

**Cómo contribuye al objetivo.** Conecta cada malla con el enlace que se mueve y explica qué parámetros gobiernan el comportamiento físico.

- Mostrar el árbol de enlaces y la orientación de los tres ejes por brazo. Dividir la explicación en URDF para la descripción del robot y MJCF para la escena MuJoCo, con base libre, actuadores, colisiones, sensores y postura `apoyo`.
- Usar la variante de Tria para explicar los parámetros y la variante MakerWorld para comprobar cómo se aplica el modelo visual. Diferenciar dimensiones y masas nominales de una calibración física real.
- Cierre comprobable. Ambos archivos cargan, los nueve actuadores aparecen en la escena y los tres sensores registran fuerza en la postura inicial. La captura muestra primero la carcasa y después las primitivas de colisión.
- Material. [Generación URDF](../build_models.py#L60) · [Generación MJCF](../build_models.py#L94) · [Prueba de importación](../test_tria.py#L10)

## Etapa 3. Marcha continua y marcha alternada

**Cómo contribuye al objetivo.** Permite ver cómo cooperan los tres brazos y comprobar qué extremo sostiene el robot en cada momento.

- Empezar en apoyo estático. Enseñar primero la recolocación de A, B y C sin despegar los extremos y después el paso alternado, en el que cada brazo se eleva por turno.
- Grabar el visor y poner junto a la imagen las fuerzas A, B y C y una referencia de desplazamiento. Explicar que el conteo comprueba contacto con el suelo y fuerza superior a 0,1 N en pasos de física de 2 ms.
- Cierre comprobable. En el ciclo de referencia hay tres apoyos continuos y un mínimo de dos durante el alternado. El vídeo y el gráfico deben salir del mismo CSV y distinguir un ciclo medido de una marcha de varios ciclos.
- Material. [Control y medición de apoyos](../demo.py#L78) · [Datos del modo continuo](../evidencia/continuo/contactos.csv) · [Datos del modo alternado](../evidencia/alternado/contactos.csv)

## Etapa 4. Plegado y rodadura en rampa

**Cómo contribuye al objetivo.** Muestra una segunda forma de movimiento y deja claro de dónde viene el impulso de esta prueba.

- Abrir el MJCF de rampa, cargar la postura `plegado` y grabar la salida desde reposo. Mostrar la pendiente, los puntos de contacto y la orientación del chasis a lo largo del recorrido.
- Cierre comprobable. Reproducir el ensayo de 28° y cotejar distancia, giro acumulado y contacto de la carcasa con el suelo con los datos grabados. Presentarlo como rodadura por gravedad desde una pose inicial plegada.
- Material. [Construcción y ensayo de rampa](../roll.py#L21) · [Resultado de referencia](../evidencia/rampa/resultado.json) · [Vídeo existente](../evidencia/rampa/tria-rampa.mp4)

## Etapa 5. Aprendizaje por refuerzo y evaluación

**Cómo contribuye al objetivo.** Enseña qué decisión aprendió la política y qué cambió frente al controlador programado.

- Explicar primero la marcha fija y las maniobras que puede escoger el agente. Mostrar observaciones, recompensa, penalización por perder apoyos, variación de fricción y postura, y evaluación con doce semillas reservadas.
- Preparar un gráfico y un ejemplo grabado. Añadir un comando para reproducir la tabla Q guardada en el visor con una semilla de evaluación, porque el punto de entrada actual entrena y exporta resultados. Indicar que el agente elige maniobras predefinidas en Tria y que los vídeos existentes con mallas de MakerWorld muestran la marcha programada.
- Cierre comprobable. Reproducir el informe de 140 episodios y comparar avance, contacto continuo y caídas. La política mantuvo los tres apoyos en 12/12 pruebas frente a 9/12 con la marcha fija, con 7,1 mm frente a 14,5 mm de avance medio por ciclo y cero caídas en ambos casos.
- Material. [Entrenamiento y evaluación](../learn.py#L78) · [Tabla Q y resultados](../evidencia/aprendizaje.json)

## Etapa 6. Grabar y montar la serie

**Cómo contribuye al objetivo.** Convierte las pruebas de ingeniería en instrucciones que otra persona puede seguir de principio a fin.

- Preparar un guion por capítulo con resultado visible al inicio, comandos comentados, captura de la ejecución y comprobación final. Grabar primero los pasos que deben seguirse y usar los clips existentes para mostrar resultados completos.
- Montar capítulos independientes con una misma nomenclatura. Mostrar rutas, teclas y parámetros en pantalla cuando se necesiten. Enlazar el código, la captura, el MP4 y los datos desde el índice de cada capítulo.
- Cierre comprobable. Un borrador por capítulo en el que los comandos, la narración y lo que aparece en pantalla coincidan. Los renders de estudio y las ejecuciones físicas deben quedar identificados en sus pies o rótulos.
- Material. [Guía actual del proyecto](../README.md) · [Evidencias de partida](../evidencia)

## Etapa 7. Verificar y empaquetar

**Cómo contribuye al objetivo.** Comprueba que el simtorial funciona para quien recién obtiene el código y los modelos.

- Probar los comandos en orden desde un paquete limpio. Comprobar versiones, rutas relativas, carga de modelos, nombres de archivos, sincronía de audio y vídeo, y coherencia entre los resultados y los gráficos.
- Entregar un índice, archivos editables, comandos comentados, datos y versiones finales de los vídeos. El paquete reproducible usa los recursos de Tria y documenta la importación local de los STL de MakerWorld.
- Cierre comprobable. La persona puede recorrer los capítulos en orden, repetir las pruebas y encontrar el resultado esperado en cada punto de control.

## Trabajo posterior de investigación

La marcha de varios ciclos, la transición automática de marcha a plegado, la rodadura autónoma en llano y una política que controle directamente los motores son extensiones. Pueden convertirse en una segunda parte con pruebas propias. La serie inicial puede cerrarse con lo que ya se ha medido.
