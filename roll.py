"""Prueba de rodadura por gravedad del robot plegado sobre una rampa."""

import argparse
import json
from math import degrees, radians
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from demo import HEIGHT, ROOT, WIDTH, FPS

# Pendiente de la rampa en grados y postura plegada repetida en los tres brazos.
SLOPE = 28
TUCK = (0, .87, 2.19)*3


def build_ramp():
    """Genera `tria-rampa.xml`: inclina el suelo y añade la postura inicial `plegado`."""
    path = ROOT/'tria-rampa.xml'
    xml = ET.parse(ROOT/'tria.xml')
    xml.getroot().set('model', 'tria_rampa')
    floor = xml.find('worldbody/geom')
    floor.set('euler', f'0 {radians(SLOPE):.12g} 0')
    floor.set('friction', '1 .02 .004')
    floor.set('size', '0 0 .03')
    reset = xml.find('keyframe/key')
    reset.set('name', 'plegado')
    reset.set('qpos', ' '.join(map(str, (0, 0, .122, 1, 0, 0, 0)+TUCK)))
    reset.set('ctrl', ' '.join(map(str, TUCK)))
    xml.write(path, encoding='utf-8', xml_declaration=True)
    return path


def run(output=None, model_path=ROOT/'tria-rampa.xml'):
    """Deja rodar el robot plegado durante 70 fotogramas (2,8 s) y mide avance, giro y contacto.

    Con `output`, además graba el vídeo, dos capturas y `resultado.json`.
    """
    model = mujoco.MjModel.from_xml_path(str(model_path))
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, model.key('plegado').id)
    mujoco.mj_forward(model, data)
    velocity = np.empty(6)
    angle = 0.
    shell_frames = 0
    shell = model.geom('carcasa').id
    floor = model.geom('floor').id
    base = model.body('base').id

    def simulate(capture=None):
        """Avanza la física acumulando el giro y los pasos con la carcasa en el suelo."""
        nonlocal angle, shell_frames
        for frame in range(70):
            for _ in range(round(1/FPS/model.opt.timestep)):
                mujoco.mj_step(model, data)
                mujoco.mj_objectVelocity(model, data, mujoco.mjtObj.mjOBJ_BODY, base, velocity, 0)
                # Integral de la velocidad angular mundial alrededor de Y: vueltas dadas.
                angle += velocity[1]*model.opt.timestep
                shell_frames += any({contact.geom1, contact.geom2} == {shell, floor} for contact in data.contact)
            if capture is not None:
                capture(frame)

    if output is None:
        simulate()
    else:
        ffmpeg = shutil.which('ffmpeg')
        if ffmpeg is None:
            raise RuntimeError('La grabación requiere FFmpeg en PATH')
        output.mkdir(parents=True, exist_ok=True)
        camera = mujoco.MjvCamera()
        camera.type = mujoco.mjtCamera.mjCAMERA_FREE
        camera.azimuth, camera.elevation, camera.distance = 80, -15, .62
        encode = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
                  '-pixel_format', 'rgb24', '-video_size', f'{WIDTH}x{HEIGHT}', '-framerate', str(FPS),
                  '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output/'tria-rampa.mp4')]
        with mujoco.Renderer(model, HEIGHT, WIDTH) as renderer, subprocess.Popen(encode, stdin=subprocess.PIPE) as process:
            def capture(frame):
                """Renderiza con la cámara siguiendo al robot y guarda las capturas elegidas."""
                camera.lookat[:] = data.qpos[:3]
                renderer.update_scene(data, camera=camera)
                image = Image.fromarray(renderer.render())
                draw = ImageDraw.Draw(image)
                draw.rectangle((0, 0, WIDTH, 66), fill='#111c28')
                name = 'GEKKO' if model_path.name == 'gekko-rampa.xml' else 'TRIA'
                draw.text((25, 17), f'{name} / RAMPA {SLOPE}° / GIRO ACUMULADO {degrees(angle):.0f}°',
                          font=ImageFont.load_default(size=23), fill='#b6f4ff')
                process.stdin.write(image.tobytes())
                if frame in (0, 38):
                    image.save(output/('tria-plegado.png' if frame == 0 else 'tria-rodando.png'))

            try:
                simulate(capture)
            finally:
                process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError('FFmpeg no pudo generar la grabación')
    result = {'rampa_grados': SLOPE, 'duracion_s': 70/FPS, 'avance_x_m': float(data.qpos[0]),
              'giro_y_grados': degrees(angle), 'tiempo_contacto_carcasa_s': shell_frames*model.opt.timestep}
    if output is not None:
        (output/'resultado.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grabar', type=Path)
    args = parser.parse_args()
    build_ramp()
    print(json.dumps(run(args.grabar), indent=2))
