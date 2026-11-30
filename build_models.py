"""Exporta los dos modelos del robot desde las mismas cotas y articulaciones."""

from pathlib import Path
from math import cos, sin, pi
from xml.etree import ElementTree as ET

from design import BEACON_ANGLE, BEACON_HEIGHTS, COLORS, EFFORT, FOOT, HEIGHT, INERTIA, LEGS, LOWER, MASS, RANGES, REST, SHELL, UPPER, mount

ROOT = Path(__file__).resolve().parent
KINDS = ('hub', 'upper', 'lower')
JOINTS = ('yaw', 'hip', 'knee')
AXES = ('0 0 1', '0 1 0', '0 1 0')
# Posición del centro de masas a lo largo de cada segmento (m).
CENTERS = {'base': 0, 'hub': 0, 'upper': UPPER/2, 'lower': LOWER*.57}
BEACON_RGBA = '.30 .86 .97 1'


def beacon_position(height):
    """Posición XML de un indicador a la altura dada en mm, sobre la carcasa."""
    return values(.068 * cos(BEACON_ANGLE), .068 * sin(BEACON_ANGLE), height/1000)


def values(*numbers):
    """Formatea números para un atributo XML."""
    return ' '.join(f'{x:.10g}' for x in numbers)


def write(root, name):
    """Guarda el árbol XML sangrado en la raíz del proyecto."""
    ET.indent(root)
    ET.ElementTree(root).write(ROOT / name, encoding='utf-8', xml_declaration=True)


def visual_urdf(link, kind):
    """Añade la malla visual del enlace (STL en mm, escalado a m) y los indicadores del chasis."""
    visual = ET.SubElement(link, 'visual', name=f"{link.attrib['name']}_mesh")
    ET.SubElement(ET.SubElement(visual, 'geometry'), 'mesh', filename=f'stl/{kind}.stl', scale='.001 .001 .001')
    material = ET.SubElement(visual, 'material', name=f'tria_{kind}')
    ET.SubElement(material, 'color', rgba=COLORS[kind])
    if kind == 'base':
        for index, height in enumerate(BEACON_HEIGHTS):
            signal = ET.SubElement(link, 'visual', name=f'baliza_{index}')
            ET.SubElement(signal, 'origin', xyz=beacon_position(height), rpy=values(0, pi/2, BEACON_ANGLE))
            ET.SubElement(ET.SubElement(signal, 'geometry'), 'cylinder', radius='.0035', length='.005')
            ET.SubElement(ET.SubElement(signal, 'material', name='baliza'), 'color', rgba=BEACON_RGBA)


def collision_urdf(link, kind):
    """Colisiones simplificadas: esferas y cilindros, más estables y rápidos que las mallas."""
    collision = ET.SubElement(link, 'collision', name=f"{link.attrib['name']}_collision")
    geometry = ET.SubElement(collision, 'geometry')
    if kind == 'base':
        ET.SubElement(geometry, 'sphere', radius=values(SHELL-.003))
    elif kind == 'hub':
        ET.SubElement(geometry, 'sphere', radius='.018')
    else:
        span = UPPER if kind == 'upper' else LOWER
        ET.SubElement(collision, 'origin', xyz=values(span/2, 0, 0), rpy='0 1.57079632679 0')
        ET.SubElement(geometry, 'cylinder', radius='.012' if kind == 'upper' else '.010', length=values(span))
        if kind == 'lower':
            foot = ET.SubElement(link, 'collision', name=f"foot_{link.attrib['name']}")
            ET.SubElement(foot, 'origin', xyz=values(LOWER, 0, 0))
            ET.SubElement(ET.SubElement(foot, 'geometry'), 'sphere', radius=values(FOOT))


def urdf():
    """Genera `tria.urdf`: chasis y tres cadenas de hombro, brazo y antebrazo."""
    root = ET.Element('robot', name='tria')
    ET.SubElement(ET.SubElement(root, 'mujoco'), 'compiler', strippath='false', discardvisual='false')

    def add_link(name, kind):
        """Enlace con inercia, malla visual y colisión."""
        link = ET.SubElement(root, 'link', name=name)
        inertia = ET.SubElement(link, 'inertial')
        ET.SubElement(inertia, 'origin', xyz=values(CENTERS[kind], 0, 0))
        ET.SubElement(inertia, 'mass', value=values(MASS[kind]))
        ixx, iyy, izz = map(values, INERTIA[kind])
        ET.SubElement(inertia, 'inertia', ixx=ixx, iyy=iyy, izz=izz, ixy='0', ixz='0', iyz='0')
        visual_urdf(link, kind)
        collision_urdf(link, kind)

    add_link('base', 'base')
    for name, angle in LEGS:
        parent = 'base'
        origins = ((mount(angle), angle), ((0, 0, 0), 0), ((UPPER, 0, 0), 0))
        for i, kind in enumerate(KINDS):
            child = f'{name}_{kind}'
            add_link(child, kind)
            joint = ET.SubElement(root, 'joint', name=f'{name}_{JOINTS[i]}', type='revolute')
            xyz, yaw = origins[i]
            ET.SubElement(joint, 'origin', xyz=values(*xyz), rpy=values(0, 0, yaw))
            ET.SubElement(joint, 'parent', link=parent)
            ET.SubElement(joint, 'child', link=child)
            ET.SubElement(joint, 'axis', xyz=AXES[i])
            ET.SubElement(joint, 'limit', lower=values(RANGES[i][0]), upper=values(RANGES[i][1]),
                          effort=values(EFFORT[i]), velocity='8')
            ET.SubElement(joint, 'dynamics', damping='.17')
            parent = child
    write(root, 'tria.urdf')


def mjcf():
    """Genera `tria.xml`: escena con base libre, nueve servos de posición y tres sensores de contacto."""
    root = ET.Element('mujoco', model='tria')
    ET.SubElement(root, 'compiler', angle='radian', inertiafromgeom='false', meshdir='stl')
    ET.SubElement(root, 'option', timestep='.002', integrator='implicitfast')
    style = ET.SubElement(root, 'visual')
    ET.SubElement(style, 'global', offwidth='1000', offheight='720')
    ET.SubElement(style, 'headlight', ambient='.3 .3 .3', diffuse='.6 .6 .6')
    default = ET.SubElement(root, 'default')
    ET.SubElement(default, 'joint', damping='.17', armature='.002')
    ET.SubElement(default, 'geom', friction='1 .005 .0001')
    assets = ET.SubElement(root, 'asset')
    for kind in MASS:
        ET.SubElement(assets, 'mesh', name=kind, file=f'{kind}.stl', scale='.001 .001 .001')
    ET.SubElement(assets, 'texture', name='grid', type='2d', builtin='checker', rgb1='.12 .16 .20', rgb2='.19 .24 .28', width='128', height='128')
    ET.SubElement(assets, 'material', name='floor', texture='grid', texrepeat='8 8')
    ET.SubElement(assets, 'material', name='baliza', rgba=BEACON_RGBA, emission='.7')
    world = ET.SubElement(root, 'worldbody')
    ET.SubElement(world, 'light', pos='.2 -.5 .8', dir='-.2 .5 -.8', diffuse='.7 .7 .7')
    ET.SubElement(world, 'geom', name='floor', type='plane', size='2 2 .03', material='floor')
    actuators = ET.SubElement(root, 'actuator')
    sensors = ET.SubElement(root, 'sensor')
    contacts = ET.SubElement(root, 'contact')

    def add_body(parent, name, kind, **transform):
        """Cuerpo con inercia explícita y malla solo visual."""
        body = ET.SubElement(parent, 'body', name=name, **transform)
        ET.SubElement(body, 'inertial', pos=values(CENTERS[kind], 0, 0), mass=values(MASS[kind]), diaginertia=values(*INERTIA[kind]))
        ET.SubElement(body, 'geom', type='mesh', mesh=kind, rgba=COLORS[kind], contype='0', conaffinity='0', group='2')
        return body

    def collision(body, shape, **params):
        """Geometría de colisión invisible."""
        ET.SubElement(body, 'geom', type=shape, rgba='0 0 0 0', **params)

    base = add_body(world, 'base', 'base', pos=values(0, 0, HEIGHT))
    ET.SubElement(base, 'freejoint', name='root')
    for height in BEACON_HEIGHTS:
        ET.SubElement(base, 'geom', type='cylinder', pos=beacon_position(height), size='.0035 .0025',
                      zaxis=values(cos(BEACON_ANGLE), sin(BEACON_ANGLE), 0), material='baliza',
                      contype='0', conaffinity='0', group='2')
    collision(base, 'sphere', name='carcasa', size=values(SHELL-.003))
    for name, angle in LEGS:
        # El hombro nace dentro de la carcasa: sin esta exclusión chocarían siempre.
        ET.SubElement(contacts, 'exclude', body1='base', body2=f'{name}_upper')
        parent = base
        frames = ({'pos': values(*mount(angle)), 'euler': values(0, 0, angle)},
                  {}, {'pos': values(UPPER, 0, 0)})
        for i, kind in enumerate(KINDS):
            body = add_body(parent, f'{name}_{kind}', kind, **frames[i])
            joint_name = f'{name}_{JOINTS[i]}'
            ET.SubElement(body, 'joint', name=joint_name, axis=AXES[i], range=values(*RANGES[i]))
            ET.SubElement(actuators, 'position', name=joint_name, joint=joint_name, kp='43', kv='1.7',
                          ctrlrange=values(*RANGES[i]), forcerange=values(-EFFORT[i], EFFORT[i]))
            parent = body
            if kind == 'hub':
                collision(body, 'sphere', size='.018')
            else:
                span = UPPER if kind == 'upper' else LOWER
                collision(body, 'capsule', fromto=values(0, 0, 0, span, 0, 0), size='.012' if kind == 'upper' else '.010')
        collision(parent, 'sphere', name=f'foot_{name}', size=values(FOOT), pos=values(LOWER, 0, 0),
                  condim='6', friction='1 .012 .028')
        ET.SubElement(parent, 'site', name=f'foot_{name}', size=values(FOOT+.001), pos=values(LOWER, 0, 0), rgba='0 0 0 0')
        ET.SubElement(sensors, 'touch', name=f'contact_{name}', site=f'foot_{name}')
    init = (0, 0, HEIGHT+.002, 1, 0, 0, 0) + REST*len(LEGS)
    ET.SubElement(ET.SubElement(root, 'keyframe'), 'key', name='apoyo', qpos=values(*init), ctrl=values(*(REST*len(LEGS))))
    write(root, 'tria.xml')


if __name__ == '__main__':
    urdf()
    mjcf()
