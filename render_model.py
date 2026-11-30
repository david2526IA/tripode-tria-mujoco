"""Monta los STL del robot en Blender y genera una vista de estudio."""

import sys
from pathlib import Path
from math import cos, sin, pi

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from design import BEACON_ANGLE, BEACON_HEIGHTS, HEIGHT, LEGS, REST, UPPER, mount


def material(name, color, roughness, metal, emission=0):
    """Material PBR con color, rugosidad, metalicidad y emisión."""
    paint = bpy.data.materials.new(name)
    paint.diffuse_color = (*color, 1)
    paint.use_nodes = True
    shader = paint.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Emission Color'].default_value = (*color, 1)
    shader.inputs['Emission Strength'].default_value = emission
    return paint


def pose(raised=False):
    """Genera `(objeto, pieza, matriz)` de las diez piezas; `raised` levanta el brazo C."""
    centered = Matrix.Translation((0, 0, HEIGHT))
    yield 'Chasis', 'base', centered
    for name, azimuth in LEGS:
        yaw = .82 if raised and name == 'C' else 0
        root = centered @ Matrix.Translation(mount(azimuth)) @ Matrix.Rotation(azimuth+yaw, 4, 'Z')
        hip, knee = (-1.35, 1.52) if raised and name == 'C' else REST[1:]
        upper = root @ Matrix.Rotation(hip, 4, 'Y')
        lower = upper @ Matrix.Translation((UPPER, 0, 0)) @ Matrix.Rotation(knee, 4, 'Y')
        for label, frame in (('hub', root), ('upper', upper), ('lower', lower)):
            yield f'{name}_{label}', label, frame


def aim(obj, target):
    """Orienta una cámara o luz hacia el punto `target`."""
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z', 'Y').to_euler()


def lighting(name, xyz, intensity, size, color):
    """Añade una luz de área apuntando al robot."""
    source = bpy.data.lights.new(name, 'AREA')
    source.energy, source.size, source.color = intensity, size, color
    fixture = bpy.data.objects.new(name, source)
    bpy.context.collection.objects.link(fixture)
    fixture.location = xyz
    aim(fixture, (0, 0, .13))


def build(destination):
    """Monta la escena con materiales, luces y cámara, la guarda y renderiza la vista de estudio."""
    destination.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    paints = {'base': material('Espinel', (.037, .048, .061), .41, .25),
              'hub': material('Bronce', (.35, .22, .11), .33, .62),
              'upper': material('Grafito', (.058, .069, .079), .41, .3),
              'lower': material('Antracita', (.037, .047, .059), .42, .25)}
    prototypes = {}
    for name, kind, frame in pose():
        if kind not in prototypes:
            bpy.ops.wm.stl_import(filepath=str(ROOT/'stl'/f'{kind}.stl'))
            obj = bpy.context.selected_objects[0]
            # Los STL están en milímetros; Blender trabaja aquí en metros.
            obj.data.transform(Matrix.Scale(.001, 4))
            prototypes[kind] = obj.data
            obj.data.materials.append(paints[kind])
            for face in obj.data.polygons:
                face.use_smooth = True
        else:
            obj = bpy.data.objects.new(name, prototypes[kind])
            bpy.context.collection.objects.link(obj)
        obj.name, obj.matrix_world = name, frame

    led = material('Indicadores turquesa', (.055, .64, .78), .22, .2, 2.5)
    for index, height in enumerate(BEACON_HEIGHTS):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.0035, depth=.005,
            location=(.068*cos(BEACON_ANGLE), .068*sin(BEACON_ANGLE), HEIGHT+height/1000),
            rotation=(0, pi/2, BEACON_ANGLE))
        bpy.context.object.name = f'Indicador {index+1}'
        bpy.context.object.data.materials.append(led)

    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -.001))
    bpy.context.object.data.materials.append(material('Suelo', (.074, .091, .107), .42, .1))
    bpy.ops.object.camera_add(location=(.28, .58, .38))
    camera = bpy.context.object
    camera.data.lens = 44
    aim(camera, (0, 0, .129))
    scene = bpy.context.scene
    scene.camera = camera
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 18
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = '//tria-estudio.png'
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value = .25
    lighting('Clave', (.31, .48, .72), 29, .5, (.78, .9, 1))
    lighting('Relleno', (-.55, .31, .42), 21, .4, (1, .79, .60))
    lighting('Recorte', (.20, -.52, .43), 35, .35, (.65, .83, 1))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
                area.spaces.active.shading.color_type = 'MATERIAL'
    bpy.ops.wm.save_as_mainfile(filepath=str(destination/'tria.blend'))
    bpy.ops.render.render(write_still=True)


def render_gesture(destination):
    """Pose de presentación con dos manos en el suelo y la tercera arriba."""
    for name, _, frame in pose(raised=True):
        bpy.data.objects[name].matrix_world = frame
    scene = bpy.context.scene
    camera = scene.camera
    camera.location = (.40, .60, .325)
    camera.data.lens = 46
    aim(camera, (0, 0, .153))
    scene.cycles.samples = 16
    scene.render.filepath = str(destination/'tria-gesto.png')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    arguments = sys.argv[sys.argv.index('--')+1:]
    output = Path(arguments[0]).resolve()
    if '--gesto' in arguments:
        render_gesture(output)
    else:
        build(output)
        render_gesture(output)
