"""Genera sólidos editables de FreeCAD, ensamblaje STEP y cuatro STL en mm."""

from pathlib import Path
from math import degrees, cos, sin

import FreeCAD as App
import Mesh
import Part

from design import BEACON_ANGLE, BEACON_HEIGHTS, FOOT, HEIGHT, LEGS, LOWER, REST, SHELL, UPPER, mount

ROOT = Path(__file__).resolve().parent
V = App.Vector


def link(length, width, end_width):
    """Segmento de brazo: sólido de revolución a lo largo de X que se estrecha hacia el extremo (mm)."""
    sections = [(-9, 8), (4, width), (length*.34, width*1.13),
                (length-10, end_width*.9), (length+8, end_width*.8)]
    wires = [Part.Wire([Part.Circle(V(x, 0, 0), V(1, 0, 0), r).toShape()])
             for x, r in sections]
    return Part.makeLoft(wires, True)


def pin(center, radius, length, axis):
    """Cilindro desde `center` en la dirección `axis` (mm)."""
    return Part.makeCylinder(radius, length, V(*center), V(*axis))


def rounded_link(start, end, radius):
    """Barra con extremos esféricos entre dos puntos; se usa para los dedos."""
    a, b = V(*start), V(*end)
    delta = b-a
    return Part.makeCylinder(radius, delta.Length, a, delta).fuse(Part.makeSphere(radius,a)).fuse(Part.makeSphere(radius,b))


def part_shapes():
    """Los cuatro sólidos únicos en mm: carcasa, hombro, brazo y antebrazo con mano."""
    base = Part.makeSphere(SHELL*1000)
    for z in (-27, 27):
        groove = pin((0, 0, z-1.8), 75, 3.6, (0, 0, 1)).cut(
            pin((0, 0, z-2), 63, 4, (0, 0, 1)))
        base = base.cut(groove)
    axis = (cos(BEACON_ANGLE), sin(BEACON_ANGLE), 0)
    for z in BEACON_HEIGHTS:
        base = base.cut(pin((65*axis[0], 65*axis[1], z), 3.8, 10, axis))
    hub = Part.makeSphere(17)
    hub = hub.fuse(pin((0, 0, -13), 13, 26, (0, 0, 1)))
    upper = link(UPPER*1000, 11.5, 8.5)
    lower = link(LOWER*1000, 9.5, 7.5)
    upper = upper.fuse(pin((UPPER*1000, -12, 0), 9.6, 24, (0, 1, 0)))
    for x in (14, 88):
        upper = upper.cut(pin((x, -16, 0), 4, 32, (0, 1, 0)))
    wrist = Part.makeSphere(10, V(LOWER*1000-5, 0, 0))
    palm = Part.makeSphere(1)
    scale = App.Matrix()
    scale.A11, scale.A22, scale.A33 = 12.5, 12, 10
    palm = palm.transformGeometry(scale)
    palm.translate(V(LOWER*1000+3, 0, 0))
    hand = wrist.fuse(palm)
    for y, reach in ((-17, 23), (0, 30), (17, 23)):
        tip = (LOWER*1000+FOOT*1000-3.9, y, reach)
        knuckle = (LOWER*1000+10, y*.62, 12)
        finger = rounded_link((LOWER*1000+6, y*.35, 3), knuckle, 4.2)
        finger = finger.fuse(rounded_link(knuckle, tip, 3.6))
        hand = hand.fuse(finger)
    lower = lower.fuse(hand)
    return {name: shape.removeSplitter() for name, shape in
            dict(base=base, hub=hub, upper=upper, lower=lower).items()}


def build():
    """Valida los sólidos, exporta STL y monta las diez piezas en FCStd y STEP."""
    mesh_dir = ROOT / 'stl'
    cad_dir = ROOT / 'cad'
    mesh_dir.mkdir(exist_ok=True)
    cad_dir.mkdir(exist_ok=True)
    shapes = part_shapes()
    for name, shape in shapes.items():
        if not shape.isValid() or len(shape.Solids) != 1:
            raise RuntimeError(f'Sólido inválido: {name}')
        # Tolerancia de teselado en mm.
        vertices, facets = shape.tessellate(.16)
        Mesh.Mesh([[vertices[i] for i in face] for face in facets]).write(str(mesh_dir / f'{name}.stl'))

    doc = App.newDocument('Tria')
    compound = []

    def add(name, model, frame):
        """Coloca una copia de un sólido en el ensamblaje."""
        part = doc.addObject('PartDesign::Feature', name)
        part.Shape = shapes[model].copy()
        part.Placement = frame
        compound.append(part.Shape.copy())

    add('Chasis', 'base', App.Placement(V(0, 0, HEIGHT*1000), App.Rotation()))
    for name, angle in LEGS:
        x, y, _ = mount(angle)
        root = App.Placement(V(x*1000, y*1000, HEIGHT*1000), App.Rotation(V(0, 0, 1), degrees(angle)))
        hip = root.multiply(App.Placement(V(), App.Rotation(V(0, 1, 0), degrees(REST[1]))))
        knee = hip.multiply(App.Placement(V(UPPER*1000, 0, 0), App.Rotation(V(0, 1, 0), degrees(REST[2]))))
        for kind, frame in (('hub', root), ('upper', hip), ('lower', knee)):
            add(f'{name}_{kind}', kind, frame)
    doc.recompute()
    doc.saveAs(str(cad_dir / 'tria.FCStd'))
    Part.makeCompound(compound).exportStep(str(cad_dir / 'tria.step'))
    print('CAD y cuatro STL verificados')


if __name__ == '__main__':
    build()
