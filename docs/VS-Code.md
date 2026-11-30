# Entrenar y probar el Gekko en VS Code

Abre la carpeta del proyecto con **Archivo → Abrir carpeta**. Desde la paleta de comandos, ejecuta **Tasks: Run Task** y elige una tarea que empiece por **Gekko**. Funcionan con PowerShell en Windows. Crea un entorno virtual de Python 3.11 e instala `requirements.txt`. El modelo detallado de `salidas/` no se distribuye: se genera con `gekko_detallado.py` a partir del ZIP del autor. Para grabar vídeo, FFmpeg debe estar en PATH.

## Tareas disponibles

| Tarea | Resultado |
| --- | --- |
| Entrenar ambas (8 h) | Alterna cinco generaciones de rodadura y 12 episodios de marcha |
| Entrenar marcha (8 h) y Entrenar rodadura (8 h) | Dedican la sesión a la habilidad elegida |
| Ver estado | Muestra el PID, la actividad actual y las métricas del último bloque |
| Parar al acabar el bloque | Solicita una parada con checkpoint |
| Abrir modelo en MuJoCo | Abre el MJCF interactivo con las mallas cargadas |
| Ejecutar pruebas | Ejecuta la suite de regresión |
| Grabar ultima marcha y Grabar ultima rodadura | Reproduce y graba el checkpoint más reciente |

El entrenamiento es local y usa CPU. El lanzador queda en segundo plano y pide a Windows que mantenga despierto el sistema durante la sesión. Al cumplirse el tiempo termina el bloque en curso y guarda su estado. Cada tarea toma su último checkpoint al reiniciar. El bloqueo de sesión evita que dos entrenamientos escriban en los mismos archivos.

## Comandos de PowerShell

Ejecuta los comandos desde esta carpeta. Cada línea usa una política de ejecución acotada a la invocación.

```powershell
# Abre la carpeta actual en VS Code.
code .

# Comprueba el proceso y el resultado del último bloque.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Estado

# Entrena ambas habilidades durante ocho horas, retomando sus checkpoints.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Iniciar -Horas 8

# Entrena solo la rodadura durante una hora.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Iniciar -Tarea rodadura -Horas 1

# Entrena solo la marcha durante una hora.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Iniciar -Tarea marcha -Horas 1

# Graba la política de marcha en modo de evaluación.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Reproducir -Tarea marcha

# Graba la última política de rodadura.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Reproducir -Tarea rodadura

# Abre el modelo en el visor. Carga la pose apoyo o foto en el selector Key.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Simulador

# Ejecuta las pruebas automatizadas.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Probar

# Pide una parada al acabar el bloque actual.
powershell -NoProfile -ExecutionPolicy Bypass -File .\gestionar.ps1 -Accion Parar
```

## Archivos y mediciones

- `salidas/gekko-detallado/` contiene el modelo articulado, las mallas, el STL y la captura frontal. `salidas/final/` contiene los recursos de Blender de Tria.
- `evidencia/rodadura-rl/` conserva la corrida de referencia: sus 50 checkpoints, recompensas, datos y gráfica. [Memoria técnica del experimento](rodadura-rl.md).
- `entrenamientos/estado.json`, `historial.jsonl` y los registros `*.log` reflejan las sesiones nuevas. Cada habilidad guarda vídeos al completar su primer bloque y luego aproximadamente cada hora. Las reproducciones manuales se escriben en `entrenamientos/reproducciones/`.
- Marcha usa Q-learning sobre cinco configuraciones de un controlador programado. Empieza con los pesos de Tria transferidos al Gekko y refina la tabla Q. La recompensa por fase es `100 × (avance X − 0,6 × |deriva Y|) − 0,08 × fotogramas con menos de 3 apoyos − 0,7 × pérdida de algún apoyo − 5 × caída`. Cada checkpoint conserva los retornos y métricas por episodio, el generador aleatorio y la tabla Q. La selección de marcha tiene su propia validación (41001–41003).
- Rodadura continúa CEM desde la generación 50. Guarda población, semillas, retornos, métricas físicas y estado del optimizador. Se arranca de canto. Cada habilidad tiene una política independiente.

## Añadir una habilidad

En `noche.py`, añade una función que reciba la carpeta de resultados y el número de procesos. Debe ejecutar un bloque corto, guardar un checkpoint que permita reanudar y devolver su ruta y métricas. Define el estado inicial, las acciones, la recompensa y semillas de evaluación separadas. Registra la función y su grabador opcional en `TASKS`. Añade el nombre a las opciones de `gestionar.ps1` y una tarea equivalente a `.vscode/tasks.json`. Usa una carpeta de resultados propia para evitar mezclar checkpoints si cambian las observaciones o la recompensa. Una primera habilidad nueva puede ser la transición de la postura de marcha a la postura inicial de rodadura.

## Leer los checkpoints y comparar vídeos

En rodadura, `gen-*.json` registra una generación. `policies` y `train_runs` se corresponden por índice. Dentro de cada candidato, los episodios siguen `train_seeds`. En validación, `selected` identifica el candidato cuyos pesos se guardan en `weights`. Puede mantenerse la misma política durante varias generaciones. `mean`, `sigma` y `rng` permiten continuar la búsqueda. En la sesión larga, cada archivo guarda la fila de su propia generación para acotar el uso de disco.

En marcha, `episodios-*.json` guarda la tabla `q`, el contador acumulado y el estado del generador. `train` recoge las 12 experiencias del bloque con la tasa de exploración `epsilon`. `validation` evalúa la política sin exploración. En ambas tareas, el retorno mayor indica mejor resultado según la recompensa de esa habilidad. El avance se mide en metros.

Los clips automáticos se guardan en `entrenamientos/<habilidad>/videos/`. El nombre del MP4 identifica el checkpoint y se acompaña de un PNG y un JSON con semilla y métricas. Cada habilidad usa la misma semilla en sus clips para comparar hitos. Para grabar un checkpoint concreto, se puede llamar al grabador de `noche.py` desde una terminal con el entorno Python de la carpeta configurado, o usar el siguiente comando comentado para rodadura.

```powershell
# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Cambia 060 por la generación que quieras reproducir. El clip se guarda en salidas/replay.
python entrenar_rodadura.py --reproducir entrenamientos/rodadura/checkpoints/gen-060.json --duracion-prueba 6 --salida salidas/replay

# Sustituye 000012 por el checkpoint de marcha que quieras grabar. La entrada del ejemplo es la ruta del primer bloque.
python -c "from pathlib import Path; from noche import march_video; d=Path('salidas/replay'); d.mkdir(parents=True, exist_ok=True); march_video(Path('entrenamientos/marcha/episodios-000012.json'),d/'marcha-000012')"
```

## Modelo de referencia de la generación 75

La marcha y la rodadura de esta carpeta cargan **el Gekko detallado de la generación 75**, en `salidas/gekko-detallado/gekko.xml`, con sus piezas en `salidas/gekko-detallado/mallas/`. Los checkpoints de rodadura 75 y marcha 12 registran el mismo SHA-256 del XML: `0350a695a7735ce7020fd05abb4cf717983d5db61435ff279a8d140098c1a6dc`. La sesión comprueba esa identidad al iniciar y la registra en `entrenamientos/estado.json` y en los metadatos de las nuevas grabaciones.

En marcha, el Gekko empieza de pie con las tres manos hacia el suelo y el ojo arriba. En rodadura empieza de canto y la esfera gira con los brazos recogidos durante parte del movimiento. Los vídeos originales usaban distinto ángulo, distancia y fondo. Las nuevas grabaciones usan la misma vista y el mismo suelo cuadriculado del vídeo 75, e identifican el modelo y la habilidad en pantalla. La tabla Q que inicializa la marcha procede de Tria. Todos los episodios de marcha lanzados desde estas tareas de VS Code se ejecutan en el Gekko detallado.
