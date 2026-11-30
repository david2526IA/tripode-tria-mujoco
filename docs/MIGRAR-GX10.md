# Llevar Gekko MuJoCo RL al ASUS GX10

El GX10 usa DGX OS sobre Linux ARM64. Crea un entorno Python nuevo en el equipo. El modelo, las mallas, los scripts y los checkpoints JSON se pueden transferir. El ZIP incluye esos archivos, las evaluaciones y los vídeos seleccionados. El historial completo de la corrida de Windows queda en el equipo de origen. El paquete no se distribuye en este repositorio porque incluye el modelo con mallas de terceros.

## Transferencia

Copia el ZIP por USB o por SSH. Para SSH, usa el usuario y el nombre o IP del GX10. En PowerShell:

```powershell
# Sustituye usuario y gx10 por los datos de tu máquina.
scp "ruta\al\Gekko-GX10.zip" usuario@gx10:~/
```

En una terminal del GX10:

```bash
# Confirma la arquitectura y la versión de Python.
uname -m
python3 --version

# Extrae el proyecto en tu carpeta personal.
mkdir -p ~/gekko-rl
unzip ~/Gekko-GX10.zip -d ~/gekko-rl
cd ~/gekko-rl

# Crea el entorno local. MuJoCo 3.5.0 ofrece ruedas ARM64 para Python 3.12.
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# Ejecuta las pruebas y confirma que el mismo modelo carga con 12 actuadores.
python -m unittest -v
python -c 'from entrenar_rodadura import Wheel; w=Wheel(); print(w.m.nu); assert w.m.nu==12'

# Ejecuta una generación para comprobar que el checkpoint de marcha v2 reanuda.
OPENBLAS_NUM_THREADS=1 python entrenar_marcha_adaptativa.py --recompensa-v2 --generaciones 1

# Elige el checkpoint más nuevo por número, incluso al superar la generación 999.
ckpt=$(find entrenamientos/rodadura/checkpoints -name 'gen-*.json' | sort -V | tail -n 1)
num=$(basename "$ckpt" .json)
num=${num#gen-}

# Crea una corrida independiente y mide una generación de rodadura con 8 procesos.
OPENBLAS_NUM_THREADS=1 python entrenar_rodadura.py --reanudar "$ckpt" --generaciones "$((10#$num+1))" --poblacion 40 --workers 8 --salida salidas/rodadura-gx10
```

Las pruebas anteriores usan CPU. Las tareas PowerShell de VS Code y el lanzador nocturno de Windows se conservan como referencia. En el GX10, usa la terminal Linux o VS Code Remote SSH para trabajar sobre la carpeta remota. Para los vídeos necesitas FFmpeg y un backend de render disponible en el equipo. El entrenamiento y la evaluación numérica funcionan sin abrir el visor.

## Qué conviene mejorar antes de usar la GPU

La marcha v2 aumenta la velocidad en un ciclo, pero todavía deriva y no se ha validado durante varios ciclos. La mejor puntuación de validación de rodadura tampoco garantiza una trayectoria estable con semillas nuevas. Compara primero los mismos checkpoints con métricas de velocidad, desvío, caídas y distancia en varios ciclos.

Para sacar partido de la GPU, el siguiente proyecto es portar el entorno a simulación por lotes en MJX o MJX-Warp, comprobar la compatibilidad ARM64/GB10 y contrastar los contactos y las métricas con MuJoCo clásico. Medir el rendimiento con varios tamaños de lote antes de lanzar entrenamientos largos. El hardware por sí solo no corrige una recompensa ni una política que carece de información de rumbo.
