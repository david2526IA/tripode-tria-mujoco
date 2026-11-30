# Atribuciones y material de terceros

## Personaje

El diseño se inspira en el Dwarf Gekko de *Metal Gear Solid*, obra y marca de Konami. Este es un proyecto de aficionado, sin afiliación ni respaldo de Konami. Los enlaces a guías y metraje son referencias externas; no se incluye material del juego.

## Mallas de Snake84FOX

Algunas variantes del proyecto montan localmente siete piezas del modelo publicado por **Snake84FOX** en [MakerWorld](https://makerworld.com/es/models/2950949-metal-gear-solid-dwarf-gekko#profileId-3306331), bajo la *MakerWorld Exclusive License*.

- **Este repositorio no contiene esas mallas** ni ficheros derivados de su geometría.
- **Tampoco publica vídeos o capturas** generados con ellas.
- Quien quiera usar esa variante debe descargar el ZIP desde la página del autor y cumplir su licencia. `import_makerworld.py` y `gekko_detallado.py` hacen el montaje en la carpeta `salidas/`, ignorada por git.

Los datos numéricos, pesos y gráficas del ensayo de rodadura obtenido con esa variante son resultados propios y sí se publican.

## Material propio

Los sólidos de `cad/` y `stl/`, los modelos `tria.xml`, `tria-rampa.xml` y `tria.urdf`, el código y las imágenes y vídeos de `evidencia/continuo`, `evidencia/alternado`, `evidencia/rampa` y `evidencia/tria-*.png` corresponden al diseño propio de Tria.

## Dependencias

MuJoCo, NumPy y Pillow se instalan desde `requirements.txt` y conservan sus propias licencias. FreeCAD, Blender y FFmpeg son herramientas externas.
