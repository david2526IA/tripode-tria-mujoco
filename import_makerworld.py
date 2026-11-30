"""Monta localmente las mallas de Snake84FOX sobre el modelo dinámico de Tria."""

import argparse
import hashlib
import json
from math import atan2, cos, sin
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import mujoco
import numpy as np

from demo import ALTERNATING_PHASES, ROOT, report, run, setup
from design import FOOT, LOWER, REST, SHELL, UPPER
from roll import run as roll

STL = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3, 3)), ('attribute', '<u2')])
SOURCE = 'https://makerworld.com/es/models/2950949-metal-gear-solid-dwarf-gekko#profileId-3306331'


def unit(vector):
    """Vector unitario."""
    return vector / np.linalg.norm(vector)


def mesh_frame(start, end, normal):
    """Base ortonormal con X de `start` a `end` y Z cercano a `normal`."""
    x = unit(np.subtract(end, start))
    y = unit(np.cross(normal, x))
    return np.column_stack((x, y, np.cross(x, y)))


def pieces(hand):
    """Para cada pieza: nombre, enlace, fichero, origen, rotación, escala (mm) y destino."""
    # Los puntos de origen están en mm en el sistema de coordenadas de cada STL.
    shoulder = np.array([32.60, -12.675, 0])
    angle = -atan2(shoulder[1], shoulder[0])
    align = np.array([[cos(angle), sin(angle), 0], [-sin(angle), cos(angle), 0], [0, 0, 1]])
    body_scale = SHELL*1000/37.5
    upper_start, upper_end = (74.0, -28.0, 1.8), (128.5, -53.2, 2.5)
    lower_start, lower_end = (131.2, -68.2, 4.0), (125.7, -120.0, 4.0)
    yield 'carcasa', 'base', 'Corpo centrale senza perni.stl', (0, 0, 0), align, body_scale, (0, 0, 0)
    yield 'lente', 'base', 'Bulbo corto sagomato.stl', (0, 0, 67.43), align, body_scale, (0, 0, 26*body_scale)
    yield 'rotula', 'hub', 'Palla per snodo.stl', shoulder, align, 2.3, (0, 0, 0)
    yield ('biceps', 'upper', 'Bicipite 5.stl', upper_start, mesh_frame(upper_start, upper_end, (0, 0, 1)),
           UPPER*1000/np.linalg.norm(np.subtract(upper_end, upper_start)), (0, 0, 0))
    yield ('antebrazo', 'lower', 'Avambraccio.stl', lower_start, mesh_frame(lower_start, lower_end, (0, 0, 1)),
           (LOWER-.026)*1000/np.linalg.norm(np.subtract(lower_end, lower_start)), (0, 0, 0))
    joint = (130.4, -59.0, 2.25)
    yield ('codo', 'lower', 'Articolazione.stl', joint, mesh_frame(joint, (130.4, -69.0, 2.25), (1, 0, 0)),
           1.28, (2, 0, 0))
    wrist, finger = {'Mano1': ((125.0, -133.1, 12.5), (125.3, -132.8, 41.9)),
                     'Mano2': ((211.5, -132.4, 51.0), (200.4, -132.4, 79.0))}[hand]
    yield ('mano', 'lower', f'{hand}.stl', wrist, mesh_frame(wrist, finger, (0, 1, 0)),
           1.53, ((LOWER+FOOT)*1000-45, 0, 0))


def assemble(archive, output, hand):
    """Extrae las mallas del ZIP, las lleva al sistema de cada enlace y las escribe."""
    output.mkdir(parents=True, exist_ok=True)
    meshes = output/'mallas'
    meshes.mkdir(exist_ok=True)
    parts = {}
    with ZipFile(archive) as source:
        members = {Path(item.filename).name: item for item in source.infolist() if not item.is_dir()}
        for name, link, filename, start, frame, scale, target in pieces(hand):
            if filename not in members:
                raise ValueError(f'Falta {filename} en el ZIP')
            original = source.read(members[filename])
            count = int.from_bytes(original[80:84], 'little')
            if count == 0 or len(original) != 84 + count*STL.itemsize:
                raise ValueError(f'STL binario inválido: {filename}')
            triangles = np.frombuffer(original, STL, offset=84).copy()
            vertices = ((triangles['vertices']-start) @ frame)*scale+target
            if name == 'mano':
                # Hace coincidir la cota del dedo más bajo en la postura nominal con la esfera de apoyo.
                pitch = REST[1]+REST[2]
                low = np.min(-sin(pitch)*vertices[..., 0]+cos(pitch)*vertices[..., 2])
                contact = (-sin(pitch)*LOWER-FOOT)*1000
                vertices[..., 0] += (low-contact)/sin(pitch)
            triangles['vertices'] = vertices
            triangles['normal'] = triangles['normal'] @ frame
            (meshes/f'{name}.stl').write_bytes(original[:84]+triangles.tobytes())
            parts.setdefault(link, []).append(name)
    return parts


def mjcf(source, target, parts):
    """Copia un MJCF cambiando solo la apariencia: las mallas importadas no colisionan."""
    xml = ET.parse(source)
    root = xml.getroot()
    root.set('model', 'gekko_makerworld')
    root.find('compiler').set('meshdir', 'mallas')
    materials = root.find('asset')
    for node in list(materials):
        if node.tag == 'mesh' or node.get('name') == 'baliza':
            materials.remove(node)
    materials.append(ET.Element('material', name='lente_roja', rgba='.92 .035 .022 1', emission='.75'))
    for meshes in parts.values():
        for name in meshes:
            ET.SubElement(materials, 'mesh', name=name, file=f'{name}.stl', scale='.001 .001 .001')
    for body in root.iter('body'):
        kind = body.get('name').split('_')[-1]
        for geom in list(body.findall('geom')):
            if geom.get('type') == 'mesh' or geom.get('material') == 'baliza':
                body.remove(geom)
        for name in parts.get(kind, ()):
            visual = ET.SubElement(body, 'geom', type='mesh', mesh=name, group='2',
                                   contype='0', conaffinity='0', rgba='.22 .24 .28 1')
            if name == 'lente':
                visual.attrib.pop('rgba')
                visual.set('material', 'lente_roja')
    ET.indent(xml)
    xml.write(target, encoding='utf-8', xml_declaration=True)


def urdf(target, parts):
    """Lo mismo para el URDF."""
    xml = ET.parse(ROOT/'tria.urdf')
    root = xml.getroot()
    root.set('name', 'gekko_makerworld')
    for link in root.findall('link'):
        names = parts[link.get('name').split('_')[-1]]
        for visual in link.findall('visual'):
            link.remove(visual)
        for name in names:
            visual = ET.SubElement(link, 'visual', name=f"{link.get('name')}_{name}")
            ET.SubElement(ET.SubElement(visual, 'geometry'), 'mesh', filename=f'mallas/{name}.stl', scale='.001 .001 .001')
            color = '.92 .035 .022 1' if name == 'lente' else '.22 .24 .28 1'
            ET.SubElement(ET.SubElement(visual, 'material', name=name), 'color', rgba=color)
    ET.indent(xml)
    xml.write(target, encoding='utf-8', xml_declaration=True)


def generate(archive, output, hand):
    """Monta los modelos y verifica que masas, inercias y apoyos no cambian."""
    parts = assemble(archive, output, hand)
    mjcf(ROOT/'tria.xml', output/'gekko.xml', parts)
    mjcf(ROOT/'tria-rampa.xml', output/'gekko-rampa.xml', parts)
    urdf(output/'gekko.urdf', parts)
    model, data = setup(output/'gekko.xml')
    continuo, _ = report(model, data)
    model, data = setup(output/'gekko.xml')
    alternado, _ = report(model, data, phases=ALTERNATING_PHASES)
    urdf_model = mujoco.MjModel.from_xml_path(str(output/'gekko.urdf'))
    ramp = mujoco.MjModel.from_xml_path(str(output/'gekko-rampa.xml'))
    baseline, _ = setup()
    np.testing.assert_array_equal(model.body_mass, baseline.body_mass)
    np.testing.assert_array_equal(model.body_inertia, baseline.body_inertia)
    if ((model.nu, model.nsensor, urdf_model.njnt, ramp.nu) != (9, 3, 9, 9)
            or continuo['apoyos_minimos'] != 3 or alternado['apoyos_minimos'] != 2):
        raise RuntimeError('El montaje no conserva el modelo dinámico validado')
    result = {'origen': SOURCE, 'autor': 'Snake84FOX', 'sha256_zip': hashlib.sha256(archive.read_bytes()).hexdigest(),
              'mano': hand, 'archivos': parts, 'continuo': continuo, 'alternado': alternado,
              'rampa': roll(model_path=output/'gekko-rampa.xml')}
    (output/'verificacion.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    (output/'ORIGEN.txt').write_text(f'Mallas de Snake84FOX\n{SOURCE}\nMakerWorld Exclusive License\n', encoding='utf-8')
    print(f'Adaptación local comprobada: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip', type=Path)
    parser.add_argument('--salida', type=Path, default=ROOT/'salidas'/'makerworld'/'modelo')
    parser.add_argument('--mano', choices=('Mano1', 'Mano2'), default='Mano2')
    parser.add_argument('--grabar', action='store_true', help='graba ambos patrones de marcha')
    args = parser.parse_args()
    generate(args.zip, args.salida, args.mano)
    if args.grabar:
        run(args.salida/'continuo', model_path=args.salida/'gekko.xml')
        run(args.salida/'alternado', alternating=True, model_path=args.salida/'gekko.xml')
        roll(args.salida/'rampa', model_path=args.salida/'gekko-rampa.xml')
