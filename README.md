# Tria · trípode esférico para MuJoCo

> **Proyecto de aficionado.** Se inspira en el Dwarf Gekko de *Metal Gear Solid*, marca de Konami. No está afiliado ni respaldado por Konami. Todos los resultados son de simulación.

Tria tiene una carcasa esférica de 142 mm, tres brazos radiales separados 120° y manos de tres dedos. El acabado de grafito, las juntas de bronce y los tres indicadores turquesa forman el diseño visual. Cada brazo puede sostener el robot y tiene tres articulaciones activas: giro de hombro, elevación de hombro y flexión de codo. Los segmentos miden 102 y 120 mm entre ejes. Los dedos son parte de un apoyo rígido. El modelo simulado tiene base libre, nueve accionamientos y tres sensores de contacto.

![Tria con un brazo elevado en una pose de estudio](evidencia/tria-gesto.png)

[Vista de los tres apoyos en Blender](evidencia/tria-estudio.png) · [Captura de la secuencia física en MuJoCo](evidencia/continuo/tria-apoyo.png)

## Movimiento

La descripción del Dwarf Gekko menciona rodadura y desplazamiento con los brazos. Los planos de la fundición y de la base subterránea consultados no muestran los tres extremos con suficiente detalle para medir un ciclo de marcha. Tria usa una secuencia de tres fases diseñada para esta geometría y comprobada con física, de modo que cada brazo asume el mismo papel en algún momento del ciclo. [Fundición](https://www.youtube.com/watch?v=ZRF7ujS01Dw) · [Base subterránea](https://www.youtube.com/watch?v=jZZjmvJXPSw&t=34855s) · [Descripción del personaje](https://metalgear.fandom.com/wiki/Dwarf_Gekko)

| Modo | Apoyos durante la secuencia | Movimiento medido |
| --- | --- | --- |
| [Contacto continuo](evidencia/continuo/tria-mujoco.mp4) | Tres en cada paso de física de 2 ms. Carga mínima de 4,43 N. | El extremo de cada brazo se recoloca entre 22 y 25 mm. El chasis avanza 14 mm. |
| [Paso alternado](evidencia/alternado/tria-mujoco.mp4) | Al menos dos en cada paso de física. Termina con tres. | A se eleva 9 mm, B 15 mm y C 22 mm. El chasis avanza 17 mm. |

Son pruebas de una sola secuencia A → B → C en suelo plano. En contacto continuo, los extremos deslizan ligeramente al recolocarse. En alternado, cada brazo se levanta con sus dos vecinos soportando el peso. Cada apoyo medido exige un contacto del extremo con el suelo y una lectura superior a 0,1 N. Los vídeos muestran las fuerzas simuladas en newtons. Cada carpeta contiene las capturas, los resultados y un CSV por fotograma con el mínimo medido en el intervalo.

## Rodadura con brazos plegados

El robot partió del reposo en la postura `plegado` y recorrió 2,43 m en X sobre una rampa de 28°. El chasis acumuló 1269° de giro alrededor de Y en 2,8 s. La gravedad impulsa el movimiento, y la carcasa y los brazos se alternan en el contacto con el suelo. La rodadura autónoma en llano y la transición desde la marcha siguen pendientes. [Vídeo de la rampa](evidencia/rampa/tria-rampa.mp4) · [Datos](evidencia/rampa/resultado.json)

## Aprendizaje por refuerzo

El agente tabular usa la fase del ciclo y la desviación lateral como observación. En cada fase elige entre cuatro amplitudes de avance y una maniobra conservadora. MuJoCo ejecuta la maniobra y devuelve el avance, la deriva, la pérdida de apoyos y una señal de caída. La recompensa penaliza perder cualquiera de los tres apoyos. El entrenamiento varía la fricción y la postura al reiniciar.

Tras 140 episodios de entrenamiento, la política mantuvo los tres apoyos en 12 de 12 escenarios reservados y avanzó 7,1 mm por ciclo en promedio. La marcha fija mantuvo los tres apoyos en 9 de 12 episodios y avanzó 14,5 mm. Ambas terminaron sin caídas. El avance y la recompensa media de la política aprendida fueron menores en esta evaluación. [Política y resultados por semilla](evidencia/aprendizaje.json)

## Archivos

| Archivo | Uso |
| --- | --- |
| [FreeCAD editable](cad/tria.FCStd) y [ensamblaje STEP](cad/tria.step) | Diez piezas colocadas en la postura inicial. STEP se puede abrir en Fusion. |
| [STL por pieza](stl) | Cuatro sólidos en mm: esfera, hombro, brazo superior y brazo inferior con apoyo. Las tres extremidades reutilizan las mismas piezas. |
| [URDF](tria.urdf) | Árbol del robot, límites, masas, mallas y colisiones en SI. |
| [MJCF](tria.xml) | Escena MuJoCo con suelo, base libre, apoyos y postura inicial `apoyo`. |
| [MJCF de rampa](tria-rampa.xml) | Escena de rodadura con postura inicial `plegado`. |
| Escena Blender | No se incluye: `render_model.py` la genera en `salidas/blender/`. |

El CAD utiliza sólidos de estudio con cotas definidas en [`design.py`](design.py). Las mallas describen el aspecto y las colisiones usan primitivas más sencillas. Los valores de masa, par y fricción son nominales para simulación. La imagen con el brazo alzado es una pose de estudio. Las fuerzas de apoyo proceden de los vídeos y registros de MuJoCo. Conserva la carpeta `stl/` junto al URDF y al MJCF para que ambos resuelvan las rutas relativas.

## Usar las mallas de MakerWorld

La adaptación local toma el ZIP de **Snake84FOX** y monta siete piezas del autor: carcasa, lente, rótula, bíceps, codo, antebrazo y una mano. El importador conserva la forma de cada malla y ajusta su escala y origen para encajar en el esqueleto de Tria. Las colisiones, masas, inercias, articulaciones y sensores proceden del modelo dinámico de Tria. La carcasa se orienta para alinear los hombros, por lo que la lente queda arriba en la postura de apoyo de la simulación. Las mallas montadas y los resultados se guardan en `salidas/` para uso local. [Ficha del autor y licencia](https://makerworld.com/es/models/2950949-metal-gear-solid-dwarf-gekko#profileId-3306331)

```powershell
# Genera el URDF, los dos MJCF y las grabaciones a partir del ZIP de MakerWorld.
.\.venv\Scripts\python.exe import_makerworld.py 'C:/ruta/al/Metal+Gear+Solid+Dwarf+Gekko.zip' --grabar

# Abre el visor interactivo con la secuencia de tres apoyos del modelo importado.
.\.venv\Scripts\python.exe demo.py --modelo salidas/makerworld/modelo/gekko.xml
```

La carpeta `salidas/makerworld/modelo` contiene los STL montados en `mallas/`, los archivos de simulación y `verificacion.json`. Mantén `mallas/` junto al URDF y los MJCF. La opción `--mano Mano1` permite sustituir la mano extendida por la variante curvada del mismo ZIP.

## Ejecutar en Windows

```powershell
# Crea un entorno para Python 3.11.
python -m venv .venv

# Instala las versiones usadas en la verificación.
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Prueba la importación, los dos patrones de apoyo, la rampa y las reglas de publicación.
.\.venv\Scripts\python.exe -m unittest -v

# Visualiza la secuencia de tres apoyos.
.\.venv\Scripts\python.exe demo.py

# Visualiza cómo se eleva cada brazo una vez.
.\.venv\Scripts\python.exe demo.py --alternado

# Recrea los vídeos y mediciones. Estos comandos requieren FFmpeg con libx264 en PATH.
.\.venv\Scripts\python.exe demo.py --grabar evidencia/continuo
.\.venv\Scripts\python.exe demo.py --alternado --grabar evidencia/alternado

# Regenera la escena de rampa y graba la prueba con el robot plegado.
.\.venv\Scripts\python.exe roll.py --grabar evidencia/rampa

# Entrena 140 episodios y guarda la tabla Q y la comparación de doce escenarios.
.\.venv\Scripts\python.exe learn.py --episodios 140
```

## Regenerar el diseño

```powershell
# Localiza el Python y las bibliotecas incluidos con FreeCAD 1.1.
$freecad = 'C:/Program Files/FreeCAD 1.1/bin'
$env:PYTHONPATH = $freecad

# Genera los sólidos editables, el STEP y los cuatro STL.
& "$freecad/python.exe" build_cad.py

# Regenera los XML desde las mismas cotas y límites.
python build_models.py

# Indica la ruta de Blender 4.5 LTS.
$blender = 'C:/ruta/a/blender.exe'

# Genera la escena editable y los dos renders del ensamblaje.
& $blender -b --python-exit-code 1 --python render_model.py -- salidas/blender
```

## Rodadura aprendida con los tres brazos

La [memoria del experimento](docs/rodadura-rl.md) reúne el modelo de control, los seis términos de recompensa, los comandos para entrenar o reanudar y las pruebas con cada brazo a consigna fija. Ese ensayo usa el modelo montado con las mallas de MakerWorld, así que repetirlo exige descargar el ZIP del autor. Se publican los datos, los pesos y la gráfica; los vídeos y capturas de este ensayo no se publican: muestran el modelo montado con mallas de terceros (ver [atribuciones](ATRIBUCIONES.md)).

![Retorno por generación](evidencia/rodadura-rl/recompensas.png)

## Entrenar y probar desde VS Code

La [guía de VS Code](docs/VS-Code.md) contiene las tareas para iniciar, reanudar, parar, inspeccionar, probar y grabar.

## Estado y límites

- Es un prototipo de investigación personal: no hay robot físico ni calibración de masas, pares o fricción.
- Las pruebas cubren la importación, los dos apoyos, la rampa y lo que no debe publicarse; no cubren el entrenamiento.
- La integración continua ejecuta esas pruebas y busca errores estáticos en Linux, sin render ni GPU.
- Módulos, clases y funciones llevan docstring en español. Varios parámetros de las maniobras son valores ajustados sin que el código explique cómo se obtuvieron.
- El acabado CAD y Blender está pendiente: [`diseno/ENCARGO.md`](diseno/ENCARGO.md).

## Licencia

El código, el diseño de Tria y su evidencia se publican con licencia [MIT](LICENSE). Las mallas de terceros no se incluyen ni quedan cubiertas: ver [atribuciones](ATRIBUCIONES.md).

**Autor** [David (@david2526IA)](https://github.com/david2526IA)
