# Encargo de diseño: trípode Tria

Estado: **escrito, sin empezar.** El acabado se hace en una pasada aparte, cuando el propietario la pida y en una rama propia.

## Lo que hay

| Elemento | Fichero |
| --- | --- |
| Cotas y límites articulares | `design.py` |
| CAD de estudio (diez piezas, cuatro sólidos únicos) | `build_cad.py`, `cad/tria.FCStd`, `cad/tria.step`, `stl/` |
| Escena y dos renders | `render_model.py`, `evidencia/tria-gesto.png`, `evidencia/tria-estudio.png` |
| Modelos de simulación | `tria.xml`, `tria-rampa.xml`, `tria.urdf` |

## Lo que se quiere

1. Piezas con más detalle mecánico: juntas, alojamientos de actuadores, tornillería, cableado y orden de montaje.
2. Planos acotados, vistas por pieza, lámina de ejes y vista explosionada.
3. Renders y vídeo de presentación con las trayectorias de MuJoCo, a 1920 × 1080 como mínimo.

## Restricciones

- Esfera de 142 mm, tres brazos a 120°, segmentos de 102 y 120 mm entre ejes.
- Las mallas visuales no cambian masas, inercias ni colisiones. Si cambia una cota o la física, se repiten las pruebas y las mediciones del README.
- No usar mallas de terceros ni material derivado de ellas en nada que se publique (ver `ATRIBUCIONES.md`).
- No hay hardware elegido: preguntar antes de modelar alojamientos.
- Cada imagen indica si es render o simulación física.

## Criterios de aceptación

- [ ] El CAD se regenera desde cero con los pasos escritos.
- [ ] Sólidos válidos y sin interferencias en la postura de apoyo y en la plegada.
- [ ] Ninguna cota contradice `design.py`.
- [ ] Las cuatro pruebas siguen pasando.
- [ ] Se entrega en una rama con su pull request.
