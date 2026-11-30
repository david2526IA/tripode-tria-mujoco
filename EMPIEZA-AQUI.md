# Gekko MuJoCo RL | Empieza aquí

Las carpetas `entrenamientos/` y `salidas/` aparecen al ejecutar el proyecto; no vienen en el repositorio.

Abre **Gekko.code-workspace** en VS Code. Pulsa **Ctrl+Shift+P**, busca **Tasks: Run Task** y elige una tarea que empiece por **Gekko**.

| Quiero… | Tarea de VS Code |
| --- | --- |
| Ver si está activo y qué checkpoint ha guardado | **Gekko: Ver estado** |
| Reanudar las dos habilidades durante 8 h | **Gekko: Entrenar ambas (8 h)** |
| Entrenar una sola habilidad | **Gekko: Entrenar marcha (8 h)** o **Gekko: Entrenar rodadura (8 h)** |
| Detener y guardar | **Gekko: Parar al acabar el bloque**. Espera a que **Ver estado** indique `detenido`. |
| Ver al robot en el simulador | **Gekko: Abrir modelo en MuJoCo** |
| Grabar el último checkpoint | **Gekko: Grabar ultima marcha** o **Gekko: Grabar ultima rodadura** |
| Ejecutar las pruebas del proyecto | **Gekko: Ejecutar pruebas** |

## Dónde está cada cosa

| Archivo o carpeta | Contenido |
| --- | --- |
| `entrenamientos/estado.json` e `historial.jsonl` | El estado muestra el último bloque de cada habilidad. El registro añade una línea por bloque con las métricas y el checkpoint asociado. |
| `entrenamientos/rodadura/` | `checkpoints/gen-*.json` guarda los pesos, semillas y el estado del optimizador. `videos/` guarda clips, capturas y métricas. |
| `entrenamientos/marcha/` | `episodios-*.json` guarda la tabla Q y los resultados por bloque de 12 episodios. `videos/` guarda las demostraciones. |
| `entrenamientos/reproducciones/` | Vídeos solicitados con las tareas de VS Code, identificados por checkpoint. |
| `salidas/gekko-detallado/` (se genera) | Abre `gekko.xml` en MuJoCo. `mallas/` contiene las piezas y `gekko-frontal-mm.stl` es la figura ensamblada. |
| [Evidencia de referencia](evidencia/rodadura-rl/) | Primera corrida de 50 generaciones, curva de aprendizaje y pruebas. |

Para ver un MP4, haz clic derecho en el archivo en el Explorador de VS Code, elige **Mostrar en el Explorador de archivos** y ábrelo con el reproductor de Windows. Cada vídeo automático tiene un PNG y un JSON con las mediciones del ensayo.

## Orden de lectura del código

1. [gestionar.ps1](gestionar.ps1) conecta las tareas de VS Code con el entrenamiento, las pruebas y el visor.
2. [noche.py](noche.py) alterna las dos habilidades, reanuda los checkpoints y guarda vídeos.
3. [entrenar_rodadura.py](entrenar_rodadura.py) define el arranque de canto, las acciones, la recompensa y el ajuste por CEM.
4. [learn.py](learn.py) elige variantes de marcha mediante Q-learning. [demo.py](demo.py) calcula y ejecuta la maniobra de cada brazo.
5. [evaluar_patrulla.py](evaluar_patrulla.py) mide la capacidad de rodar por un pasillo virtual. [gekko_detallado.py](gekko_detallado.py) genera el modelo articulado.

La [guía de VS Code](docs/VS-Code.md) contiene comandos de PowerShell comentados y explica los checkpoints. La [memoria de rodadura](docs/rodadura-rl.md) desglosa las recompensas. La [guía de conductas MGS4](docs/conductas-mgs4.md) recoge el objetivo final y las pruebas de cada movimiento.

```powershell
# Desde la carpeta del proyecto.
code Gekko.code-workspace
```

## Marcha más rápida

La [prueba de pasos alternos](docs/marcha-rapida.md) compara el avance, los apoyos y las caídas de la marcha nominal frente a una variante con pasos más amplios. Incluye el comando comentado para repetir la búsqueda y grabar el vídeo.

Para mejorar la marcha, consulta [Entrenamiento por habilidades](docs/entrenamiento-habilidades.md). Incluye el entrenamiento reanudable que ajusta la forma y cadencia de cada paso.
