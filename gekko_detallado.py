"""Construye la edición articulada y hornea la postura frontal a un STL en mm."""
import argparse
import json

from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

import mujoco
import numpy as np
from PIL import Image

from demo import ALTERNATING_PHASES, ROOT, run, setup, report
from import_makerworld import STL, assemble, mjcf, SOURCE


def numbers(values):
    """Formatea números para un atributo XML."""
    return ' '.join(f'{v:.10g}' for v in values)


def read_mesh(path):
    """Lee un STL binario como tabla de triángulos."""
    return np.frombuffer(path.read_bytes(), STL, offset=84).copy()


def write_mesh(path, triangles):
    """Escribe un STL binario con cabecera vacía."""
    path.write_bytes(bytes(80) + len(triangles).to_bytes(4, 'little') + triangles.tobytes())


def lathe(path, profile):
    """Gira un perfil (radio, altura en mm) alrededor del eje óptico."""
    faces = []
    angles = np.linspace(0, 2*np.pi, 81)
    for (r,z), (s,h) in zip(profile, profile[1:]):
        a = np.column_stack((r*np.cos(angles), r*np.sin(angles), np.full(81,z)))
        b = np.column_stack((s*np.cos(angles), s*np.sin(angles), np.full(81,h)))
        for i in range(80):
            for face in ([a[i],a[i+1],b[i]], [a[i+1],b[i+1],b[i]]):
                if np.linalg.norm(np.cross(face[1]-face[0], face[2]-face[0])) > 1e-7:
                    faces.append(face)
    triangles = np.zeros(len(faces), STL)
    triangles['vertices'] = faces
    normal = np.cross(triangles['vertices'][:,1]-triangles['vertices'][:,0],
                      triangles['vertices'][:,2]-triangles['vertices'][:,0])
    triangles['normal'] = normal/np.linalg.norm(normal,axis=1)[:,None]
    write_mesh(path, triangles)


def build(archive, out):
    """Monta el modelo detallado de doce actuadores a partir del ZIP del autor de las mallas.

    Ajusta piezas, añade las torsiones de codo y las posturas, y exporta un STL y una captura.
    El resultado es material derivado de terceros: se escribe en `salidas/` y no se publica.
    """
    parts = assemble(archive, out, 'Mano2')
    meshes = out/'mallas'
    # Deja visibles la rótula y la muñeca conservando las cotas de los pivotes.
    for name, scale, shift in [('biceps', .85, 12), ('antebrazo', .88, 2)]:
        tri = read_mesh(meshes/f'{name}.stl')
        tri['vertices'] *= scale
        tri['vertices'][:,:,0] += shift
        write_mesh(meshes/f'{name}.stl', tri)
    # Rótula de muñeca tomada de la esfera original y centrada bajo la palma.
    tri = read_mesh(meshes/'rotula.stl')
    tri['vertices'] *= .68
    tri['vertices'][:,:,0] += 90
    write_mesh(meshes/'muneca.stl', tri)
    parts['lower'].append('muneca')
    profiles = {
        'bisel': [(14,65),(20,65),(19,68.8),(16,70),(14,69),(14,65)],
        'iris': [(0,69),(10,69),(9.5,70.8),(6,72.2),(0,72.5)],
        'emisor': [(0,72),(4.5,72),(4.2,72.9),(2.5,73.7),(0,73.9)]}
    for name, profile in profiles.items():
        lathe(meshes/f'{name}.stl', profile)
        parts['base'].append(name)
    path = out/'gekko.xml'
    mjcf(ROOT/'tria.xml', path, parts)
    tree = ET.parse(path)
    root = tree.getroot()
    asset = root.find('asset')
    colors = dict(carcasa='.16 .155 .15', lente='.155 .009 .014', iris='.83 .022 .042',
                  emisor='1 .74 .70', bisel='.105 .10 .10', biceps='.145 .142 .14',
                  antebrazo='.12 .118 .117', mano='.093 .09 .088',
                  rotula='.071 .070 .068', codo='.18 .177 .17', muneca='.085 .084 .08')
    for name, color in colors.items():
        mat = f'acabado_{name}'
        ET.SubElement(asset, 'material', name=mat, rgba=color+' 1', specular='.48',
                      shininess='.54', emission={'iris':'.40','emisor':'.85'}.get(name,'0'))
        for geom in root.findall(f'.//geom[@mesh="{name}"]'):
            geom.attrib.pop('rgba',None)
            geom.set('material',mat)
    world = root.find('worldbody')
    floor = asset.find("material[@name='floor']")
    ET.SubElement(asset,'texture',type='skybox',builtin='gradient',rgb1='.63 .62 .59',rgb2='.37 .37 .36',width='256',height='1536')
    floor.attrib.pop('texture')
    floor.set('rgba','.53 .51 .48 1')
    ET.SubElement(world,'light',pos='-.5 -.4 .65',dir='.5 .4 -.5',diffuse='.64 .61 .57',castshadow='false')
    # La torsión gira el plano de flexión del codo. Cero recupera el plano de marcha.
    for arm in 'ABC':
        lower = world.find(f'.//body[@name="{arm}_lower"]')
        knee = lower.find('joint')
        joint = arm+'_torsion'
        lower.insert(list(lower).index(knee), ET.Element('joint', name=joint,axis='1 0 0',range='-2 2'))
        ET.SubElement(root.find('actuator'),'position',name=joint,joint=joint,kp='65',kv='2.2',
                      ctrlrange='-2 2',forcerange='-6 6')
    keys = root.find('keyframe')
    support = keys.find('key')
    ctrl = np.fromstring(support.get('ctrl'),sep=' ').reshape(3,3)
    support.set('qpos', numbers([*np.fromstring(support.get('qpos'),sep=' ')[:7],
                                 *np.insert(ctrl,2,0,axis=1).ravel()]))
    support.set('ctrl',numbers([*ctrl.ravel(),0,0,0]))
    # Coordenadas por brazo: giro, hombro, torsión y flexión.
    arms = np.array([[-.05,-.04,-1.53,1.40],[-.38,.06,1.49,1.18],[.42,.06,-1.49,1.51]])
    q = np.sqrt(.5)
    photo = ET.SubElement(keys,'key',name='foto',qpos=numbers([0,0,.22,q,0,-q,0,*arms.ravel()]),
                          ctrl=numbers([*arms[:,[0,1,3]].ravel(),*arms[:,2]]))
    ET.SubElement(world,'camera',name='frontal',pos='-.67 -.028 .20',
                  xyaxes='.042 -.999 0 .025 .001 .999',fovy='38')
    ET.indent(tree)
    tree.write(path,encoding='utf-8',xml_declaration=True)
    model = mujoco.MjModel.from_xml_path(str(path))
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model,data,model.key('foto').id)
    mujoco.mj_forward(model,data)
    posed = []
    for geom in root.findall('.//body/geom[@mesh]'):
        body = next(b for b in world.iter('body') if geom in list(b))
        state = data.body(body.get('name'))
        tri = read_mesh(meshes/(geom.get('mesh')+'.stl'))
        rot = state.xmat.reshape(3,3).T
        tri['vertices'] = tri['vertices'] @ rot + 1000*state.xpos
        tri['normal'] = tri['normal'] @ rot
        posed.append(tri)
    merged = np.concatenate(posed)
    bottom = float(merged['vertices'][:,:,2].min())
    merged['vertices'][:,:,2] -= bottom
    write_mesh(out/'gekko-frontal-mm.stl', merged)
    data.qpos[2] -= bottom*.001
    photo.set('qpos',numbers(data.qpos))
    tree.write(path,encoding='utf-8',xml_declaration=True)
    mujoco.mj_forward(model,data)
    with mujoco.Renderer(model,720,1000) as renderer:
        renderer.update_scene(data,camera='frontal')
        Image.fromarray(renderer.render()).save(out/'gekko-frontal.png')
    return path


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip',type=Path)
    parser.add_argument('--salida',type=Path,default=ROOT/'salidas'/'gekko-detallado')
    parser.add_argument('--video',action='store_true')
    args = parser.parse_args()
    path = build(args.zip,args.salida)
    model,data = setup(path)
    result,_ = report(model,data)
    model,data = setup(path)
    alternado,_ = report(model,data,phases=ALTERNATING_PHASES)
    if result['apoyos_minimos'] != 3 or alternado['apoyos_minimos'] < 2:
        raise RuntimeError(f"Apoyos mínimos medidos: {result['apoyos_minimos']}")
    (args.salida/'verificacion.json').write_text(json.dumps(dict(continuo=result,alternado=alternado),indent=2),encoding='utf8')
    if args.video:
        run(args.salida/'marcha',model_path=path)
    (args.salida/'LEEME.txt').write_text(
        'Dwarf Gekko | Mallas originales de Snake84FOX: '+SOURCE+
        '\nSTL ensamblado en mm. MJCF articulado en m. Abrir con python -m mujoco.viewer --mjcf=gekko.xml'
        '\nEn Simulation > Key, cargar foto para la pose de referencia o apoyo para la postura de marcha.'
        '\nLa foto es una pose estática. Marcha es una simulación con controlador y contactos simplificados.'
        '\nMantener mallas/ junto al XML. El STL conserva únicamente la geometría.\n',encoding='utf8')
    with ZipFile(args.salida.parent/'gekko-detallado-mujoco.zip','w',ZIP_DEFLATED) as target:
        for item in sorted(args.salida.rglob('*')):
            if item.is_file():
                target.write(item,item.relative_to(args.salida))
