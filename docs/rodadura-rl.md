# Memoria del entrenamiento de rodadura del Gekko

El objetivo del ensayo es que un Gekko de cuerpo esférico avance en +X sobre un plano empleando sus tres brazos para voltearse. El modelo tiene 12 servos de posición, cuatro por brazo. La política aprendida avanzó **0,839 m en 15 s de media**. En siete de ocho ensayos superó una vuelta de giro acumulado alrededor del eje transversal del mundo. El caso restante avanzó 0,240 m y retrocedió durante la segunda mitad. La locomoción aún presenta deriva lateral.

Los vídeos y capturas de este ensayo no se publican: muestran el modelo montado con mallas de terceros (ver [atribuciones](../ATRIBUCIONES.md)).

[Comparar los 40 ensayos](../evidencia/rodadura-rl/pruebas.csv) · [Pesos finales](../evidencia/rodadura-rl/politica.json)

## 1. Modelo y condiciones iniciales

Se usa el MJCF articulado generado a partir de las mallas de Snake84FOX. Las mallas dan forma al robot visible. Las colisiones del suelo se resuelven con la geometría física simplificada de la carcasa y los brazos. Cada episodio empieza de canto, con velocidad cero y la primera geometría a 0,5 mm del suelo. La fase inicial varía ±0,10 rad, la inclinación ±0,045 rad y la fricción del suelo y de las manos entre 0,85 y 1,10. Este ensayo cubre ese arranque específico. La transición desde la pose frontal de exposición sigue pendiente.

El [entorno y entrenador](../entrenar_rodadura.py) usan MuJoCo 3.5.0, Python 3.11.15 y NumPy 2.4.6. El paso físico es 2 ms y las consignas se actualizan cada 20 ms. El XML exacto se identifica por SHA-256 en la [configuración](../evidencia/rodadura-rl/configuracion.json).

## 2. Qué aprende la política

Se optimiza directamente el retorno episódico mediante el método de entropía cruzada (CEM). Cada brazo observa una constante, seno y coseno de su fase respecto a la gravedad, seno y coseno de un reloj a 6 rad/s y la componente vertical del eje local Z de la carcasa. Los brazos tienen desfases de 120°. Una matriz compartida de 4 × 6 pesos convierte esas entradas en consignas de giro, hombro, flexión y torsión. El controlador limita los ángulos según el MJCF. Los pesos aprenden cómo coordinar los brazos a partir del estado y del reloj.

En cada generación se evalúan 40 políticas durante 3,6 s en las mismas dos semillas. Las semillas cambian con la generación. Las ocho mejores actualizan la media y la dispersión de los pesos. Se comparan la mejor de esa población, la nueva media y, desde la segunda generación, la incumbente sobre tres semillas fijas de validación (8101–8103, 6 s). Se conserva la de mayor retorno medio en validación. La semilla del optimizador es 142. El [historial completo](../evidencia/rodadura-rl/generaciones.csv) reúne 50 generaciones, 4.000 episodios de búsqueda y 447 de validación.

## 3. Cómo se calcula la recompensa

Sea x el avance longitudinal en metros, y la deriva lateral en metros y θ la integral de la velocidad angular mundial alrededor de Y, en radianes. Para cada mano se integra la parte positiva de la fuerza de contacto del suelo en +X, en N·s. I es el menor de esos tres impulsos. T es el tiempo de contacto de la carcasa con el suelo, en segundos. El retorno es la suma de los seis términos al terminar el episodio.

| Columna del CSV | Cálculo | Qué incentiva |
|---|---|---|
| avance_giro | min(x, 0,17 θ) | Avanzar acompañado de giro en la dirección deseada |
| avance | 0,22 x | Progresar en +X |
| giro | 0,035 θ | Girar alrededor de Y |
| deriva | −0,42 abs(y) | Mantener la trayectoria |
| tres_manos | 0,07 min(I, 2) | Que también empuje la mano menos activa |
| carcasa | 0,15 min(T, 1) | Rodar con contacto de la esfera |

Durante la búsqueda se muestrean contactos y velocidades a 50 Hz. La evaluación final los integra a 500 Hz. Los retornos dependen también de la duración del episodio. En [episodios.csv](../evidencia/rodadura-rl/episodios.csv) cada fila identifica generación, candidato, semilla, mediciones, contribuciones y retorno. El [exportador](../documentar_rodadura.py) verifica la suma antes de escribir la fila.

## 4. Evolución

![Curva con la media de la población, su mejor candidato y la validación](../evidencia/rodadura-rl/recompensas.png)

| Generación | Media de búsqueda | Mejor de búsqueda | Mejor en validación |
|---|---:|---:|---:|
| 1 | −0,107 | 0,511 | 0,269 |
| 25 | 0,869 | 1,062 | 1,330 |
| 50 | 0,947 | 1,230 | 1,330 |

La validación se estabilizó en la generación 24, por lo que las generaciones 25 y 50 usan la misma política.

## 5. Evaluación con semillas reservadas

Se ejecutaron las semillas 17001–17008 durante 15 s con la política completa y cuatro controles. En los ensayos de brazo fijo se mantiene su consigna inicial durante todo el episodio. Los otros dos brazos siguen recibiendo las acciones aprendidas. Cada fila muestra la media de ocho ensayos.

| Consignas | Avance X (m) | Giro acumulado (vueltas) | Contacto de carcasa (s) | Retorno |
|---|---:|---:|---:|---:|
| Política con tres brazos | 0,839 | 1,387 | 9,956 | 1,498 |
| Tres brazos con consigna fija | −0,004 | 0,021 | 14,324 | 0,049 |
| Solo A con consigna fija | −0,116 | −0,057 | 11,983 | −0,070 |
| Solo B con consigna fija | −0,046 | −0,009 | 11,871 | −0,054 |
| Solo C con consigna fija | 0,309 | 0,583 | 9,312 | 0,563 |

Las tres manos generaron impulso longitudinal positivo en los ocho ensayos. Sus medias fueron **3,01, 3,16 y 1,94 N·s** para A, B y C. Fijar cualquiera de ellas redujo el avance medio. Del giro acumulado medio, **0,739 vueltas** ocurrieron mientras la carcasa tocaba el suelo. El resto incluye volteos apoyados en los brazos. No se ha medido la condición de rodadura sin deslizamiento. Se conserva la [evaluación individual](../evidencia/rodadura-rl/evaluacion.json) para estudiar los casos que derivan o retroceden.

## 6. Reproducir en PowerShell

Ejecutar desde la raíz del proyecto, con Python 3.11 y FFmpeg en PATH. El repositorio no incluye el modelo detallado ni sus mallas: hay que descargar el ZIP del autor y reconstruirlos con el comando de importación.

```powershell
# Crea un entorno aislado para esta reproducción.
py -3.11 -m venv .venv

# Usa el intérprete de ese entorno en todos los comandos siguientes.
$py = ".\.venv\Scripts\python.exe"

# Instala las versiones exactas de MuJoCo, NumPy y Pillow usadas por el proyecto.
& $py -m pip install -r requirements.txt

# Comprueba que el codificador de los vídeos está disponible.
ffmpeg -version

# Necesario desde el repositorio: reconstruye el MJCF y sus mallas a partir del ZIP original.
& $py gekko_detallado.py "$env:USERPROFILE\Downloads\Metal+Gear+Solid+Dwarf+Gekko.zip"

# Repite la corrida en otra carpeta para conservar intacta la evidencia de referencia.
& $py entrenar_rodadura.py --salida salidas/mi-corrida --generaciones 50 --poblacion 40 --workers 6 --video

# Genera las tablas, comprueba las recompensas y renderiza capturas y vídeos de los hitos.
& $py documentar_rodadura.py --salida salidas/mi-corrida --videos

# Reanuda la búsqueda de referencia desde la generación 49 en una carpeta independiente.
& $py entrenar_rodadura.py --reanudar evidencia/rodadura-rl/checkpoints/gen-049.json --generaciones 50 --poblacion 40 --salida salidas/desde-49

# Reproduce un checkpoint ya guardado y graba un clip de seis segundos sin entrenar.
& $py entrenar_rodadura.py --reproducir evidencia/rodadura-rl/checkpoints/gen-025.json --duracion-prueba 6 --salida salidas/replay

# Repite las 40 pruebas y actualiza el vídeo principal en la carpeta de tu propia corrida.
& $py entrenar_rodadura.py --evaluar --video --salida salidas/mi-corrida
```

Cada [checkpoint](../evidencia/rodadura-rl/checkpoints) contiene los pesos seleccionados, población evaluada, episodios y semillas, candidatos de validación, índice seleccionado, media y dispersión de la siguiente búsqueda, estado del generador aleatorio e historial. Al reanudar en otra carpeta se escriben solo las generaciones nuevas. Para exportar todos los episodios e hitos desde una corrida interrumpida, reanudar en la misma carpeta desde su último checkpoint completo. Se verificó que reanudar desde el 49 con cuatro procesos reprodujo íntegramente el checkpoint 50 generado con seis.
