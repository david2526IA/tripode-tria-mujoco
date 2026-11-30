# Prueba de marcha rápida

La marcha nocturna elige entre cinco maniobras y penaliza perder uno de los tres apoyos. En validación se ha quedado cerca de 7 mm por ciclo. Esta prueba explora pasos alternos, con permiso para levantar una mano. Usa el mismo Gekko y el mismo controlador de cinemática inversa.

El script explora 52 configuraciones en dos semillas y selecciona por avance, deriva lateral, pérdida de un segundo apoyo y caídas. Después compara seis semillas reservadas contra la marcha nominal de tres apoyos. La marcha nominal y la política nocturna tienen consignas diferentes, por lo que sus avances pueden diferir. El vídeo de la prueba se genera con la postura nominal y el JSON de comparación recoge los ensayos aleatorizados.

```powershell
# Desde la carpeta del proyecto.
code .

# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Repite la búsqueda, la validación y la grabación.
python probar_marcha_rapida.py
```

En `salidas/marcha-rapida/`, que no se publica, quedan las fases elegidas, las mediciones de cada semilla y las capturas y el vídeo. La prueba es independiente del entrenamiento nocturno. Se valida un ciclo de 14,76 s.
