# Entrenamiento por habilidades

El mismo Gekko de 12 actuadores practica marcha, rodadura y, a medida que se validen, sus transiciones. Para la marcha se añade una búsqueda que ajusta 18 parámetros de los tres pasos y un parámetro de cadencia. La cinemática inversa convierte los objetivos de las manos en consignas articulares. El retorno suma velocidad longitudinal y penaliza deriva, pasos con menos de dos apoyos y caídas.

Cada generación compara 16 candidatos en dos semillas de búsqueda. La mejor política se selecciona en otras tres. Al final se compara con la marcha alternada nominal en seis semillas reservadas. El JSON incluye avance, tiempo físico, velocidad, deriva, apoyos y caídas por semilla. Cada checkpoint guarda el estado necesario para reanudar.

```powershell
# Abre esta carpeta en VS Code.
code .

# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Entrena o reanuda 40 generaciones de marcha adaptativa.
python entrenar_marcha_adaptativa.py --generaciones 40
```

Los checkpoints y la evaluación se guardan en `salidas/marcha-adaptativa/` y `salidas/marcha-adaptativa/evaluacion.json`. Esta política es un ciclo de marcha ajustado a suelo plano. Para evaluar locomoción útil faltan ensayos de varios ciclos y objetivos a distintas distancias. La rodadura y la marcha anterior siguen accesibles desde las tareas de VS Code. La [guía de conductas](conductas-mgs4.md) define las transiciones, la dirección, la frenada y los terrenos que se ensayarán cuando la locomoción básica sea reproducible.

## Recompensa de marcha v2

La segunda corrida parte de los pesos de la generación 43. Guarda sus resultados y checkpoints en `salidas/marcha-adaptativa-v2/`. La recompensa combina velocidad longitudinal, avance neto y el menor avance de las dos mitades del ciclo. Esto premia un ciclo que progresa de principio a fin. Aumenta también las penalizaciones por deriva, caídas y tiempo con menos de dos apoyos. Cada ensayo registra los seis términos por separado.

```powershell
# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Entrena o reanuda la marcha v2 durante 60 generaciones adicionales.
python entrenar_marcha_adaptativa.py --recompensa-v2 --generaciones 60
```

En `evaluacion.json`, compara `punto_de_partida` (generación 43) con `adaptativa` en las mismas seis semillas. Usa velocidad, avance, deriva, apoyos y caídas para determinar si mejora. Un retorno mayor por sí solo no mide una mejora física entre dos recompensas distintas.

## Marcha durante cinco ciclos seguidos (30 de noviembre)

Se reinició el Gekko una sola vez por semilla. Ocho semillas nuevas compararon la alternada nominal y la marcha v2 de la generación 60. La nominal completó los cinco ciclos en 8/8, avanzó 7,62 cm de media y tuvo 0,28 cm de deriva lateral absoluta media. La v2 avanzó 17,87 cm de media hasta caer y cayó en 8/8 ensayos. Su deriva lateral absoluta media fue de 22,36 cm.

La marcha nominal es la referencia de estabilidad para el siguiente entrenamiento. Para promover otra política, evaluar ciclos consecutivos con una penalización por caída a nivel de episodio y reservar semillas para medir avance, deriva y estabilidad. El resultado de un ciclo aislado sigue disponible para comparar cadencias.

```powershell
# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Repite los cinco ciclos sin reiniciar entre pasos y guarda los detalles por semilla.
python evaluar_marcha_multiciclo.py salidas/marcha-adaptativa-v2/gen-00060.json --ciclos 5
```

Los resultados por ciclo y semilla se escriben en `salidas/marcha-multiciclo/evaluacion.json`; no se publican.
