"""Mide los apoyos de Tria durante una secuencia de tres pasos en MuJoCo."""

import argparse
import csv
import json
from math import atan2, acos, cos, sin, pi, hypot
from pathlib import Path
import shutil
import subprocess
import time

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from design import FOOT, LEGS, LOWER, RANGES, UPPER, mount

ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT, FPS = 1000, 720, 25
# Avance, desplazamiento de apoyo, transferencia inicial, descenso, retracción y elevación (m).
PHASES = (
    (.02797755646, .00241432335, .02650464605, .03117369217, .00445209038, -.00770180882),
    (.04070260161, .00638685486, .03736357518, .01762402440, .01165005573, .01051778087),
    (.03809932778, .01781796519, .02907551245, .02837157275, .01754560493, .00629452832),
)
ALTERNATING_PHASES = (
    (.04050142364, .00863446223, .07358294268, .03103460938, .07695408089, .04281160614),
    (.02991457393, .01615874775, .06795013643, .00722901291, .01491293714, .07315510372),
    (.02540449497, .04413939344, .07339549441, .02280187343, .02154578495, .00901891917),
)
# Muestras por paso (4,92 s a 25 Hz) y fuerza (N) a partir de la cual un extremo apoya.
FRAMES = 123
CONTACT_FORCE = .1


def setup(model_path=ROOT/'tria.xml'):
    """Carga el modelo en la postura `apoyo` y deja asentar los contactos 750 pasos (1,5 s)."""
    model = mujoco.MjModel.from_xml_path(str(model_path))
    data = mujoco.MjData(model)
    mujoco.mj_resetDataKeyframe(model, data, model.key('apoyo').id)
    mujoco.mj_step(model, data, nstep=750)
    return model, data


def smooth(t):
    """Rampa de coseno de 0 a 1 para t en [0, 1]; satura fuera, sin saltos de velocidad."""
    return .5 - .5*cos(pi*np.clip(t, 0, 1))


def targets(data, active, advance, backshift, pre_shift, crouch, retract, elevation):
    """Redistribuye el peso y recoloca el apoyo activo hacia +X."""
    origin = data.qpos[:3].copy()
    feet = [data.site(f'foot_{name}').xpos.copy() for name, _ in LEGS]
    angle = LEGS[active][1]
    radial = np.array([cos(angle), sin(angle), 0])
    vertical = np.array([0, 0, 1])
    forward_goal = np.array([advance, 0, 0])

    def control(t):
        """Consignas de las articulaciones en el instante `t` (s) del paso."""
        # Primero se desplaza el peso lejos del brazo activo; después se levanta y avanza.
        shift = smooth((t-.5)/1.2) * (1-smooth((t-3.3)/.9))
        lift = smooth((t-1.8)/.5) * (1-smooth((t-2.8)/.45))
        center = (origin - (pre_shift*shift+backshift*lift)*radial - crouch*shift*vertical
                  + smooth((t-3.3)/.9)*forward_goal/3)
        action = []
        for index, ((_, yaw), target) in enumerate(zip(LEGS, feet)):
            delta = target - center - mount(yaw)
            if index == active:
                delta += lift*(elevation*vertical-retract*radial) + smooth((t-2.25)/.9)*forward_goal
            # Cinemática inversa: el objetivo se pasa al plano del brazo (alcance y altura).
            forward = cos(yaw)*delta[0] + sin(yaw)*delta[1]
            lateral = -sin(yaw)*delta[0] + cos(yaw)*delta[1]
            reach, z = hypot(forward, lateral), delta[2]
            # Dos eslabones: el codo sale del teorema del coseno y el hombro, del ángulo restante.
            knee = acos(np.clip((reach**2+z**2-UPPER**2-LOWER**2)/(2*UPPER*LOWER), -1, 1))
            hip = atan2(-z, reach)-atan2(LOWER*sin(knee), UPPER+LOWER*cos(knee))
            action.extend(np.clip([atan2(lateral, forward), hip, knee],
                                  [a for a, _ in RANGES], [b for _, b in RANGES]))
        return action

    return control


def motion(model, data, phases, start=0, physics_steps=None):
    """Ejecuta una fase por brazo activo y entrega una muestra cada 1/FPS segundos.

    Cada muestra es `(brazo, fotograma, apoyos mínimos, fuerza mínima, elevación del extremo)`;
    los mínimos se toman sobre todos los pasos de física del intervalo.
    """
    # La cadencia opcional cambia el tiempo físico por muestra de la trayectoria.
    steps = physics_steps if physics_steps is not None else round(1/FPS/model.opt.timestep)
    floor = model.geom('floor').id
    feet = {model.geom(f'foot_{name}').id: index for index, (name, _) in enumerate(LEGS)}
    for active, tuning in enumerate(phases, start):
        control = targets(data, active, *tuning)
        site = data.site(f'foot_{LEGS[active][0]}')
        previous = np.array(control(0))
        for frame in range(FRAMES):
            target = np.array(control(frame/FPS))
            minimum = 3
            minimum_force = float('inf')
            # La consigna se interpola para no dar escalones a los servos.
            increment = (target-previous)/steps
            for k in range(1, steps+1):
                data.ctrl[:len(target)] = previous + k*increment
                mujoco.mj_step(model, data)
                floor_geoms = {c.geom2 if c.geom1 == floor else c.geom1
                               for c in data.contact if floor in (c.geom1, c.geom2)}
                loaded = sum(data.sensordata[index] > CONTACT_FORCE
                             for geom, index in feet.items() if geom in floor_geoms)
                minimum = min(minimum, int(loaded))
                minimum_force = min(minimum_force, float(min(data.sensordata)))
            previous = target
            yield active, frame, minimum, minimum_force, float(site.xpos[2] - FOOT)


def report(model, data, callback=None, phases=PHASES):
    """Ejecuta la secuencia y resume apoyos, fuerzas y desplazamiento.

    Devuelve `(resultado, filas)`. `callback(brazo, fotograma, fila, destacado)` permite grabar;
    `destacado` marca el fotograma más representativo de cada brazo.
    """
    initial = data.qpos[:3].copy()
    rows, peaks = [], [0.0]*3
    balance = [0]*3
    station = []
    end_positions = []
    lowest = float(initial[2])
    captured = [0.0]*3
    for active, frame, minimum, minimum_force, clearance in motion(model, data, phases):
        position = data.site(f'foot_{LEGS[active][0]}').xpos[:2].copy()
        if frame == 0:
            station.append(position)
        distance = float(np.linalg.norm(position-station[active]))
        if frame == FRAMES-1:
            end_positions.append(distance)
        mask = data.sensordata > CONTACT_FORCE
        if not mask[active] and mask.sum() == 2 and clearance > 0:
            peaks[active] = max(peaks[active], clearance)
            balance[active] += 1
        # En el paso alternado interesa la mayor elevación; en el continuo, el mayor recorrido.
        still_metric = (clearance if not mask[active] and mask.sum() == 2 else 0) if phases == ALTERNATING_PHASES else distance
        take_still = still_metric > captured[active]+.0002
        if take_still:
            captured[active] = still_metric
        lowest = min(lowest, float(data.qpos[2]))
        row = {'tiempo_s': (len(rows)+1)/FPS, 'brazo': LEGS[active][0],
               'fuerza_a_n': float(data.sensordata[0]), 'fuerza_b_n': float(data.sensordata[1]),
               'fuerza_c_n': float(data.sensordata[2]), 'apoyos_minimos': minimum,
               'fuerza_minima_n': minimum_force,
               'altura_apendice_m': clearance, 'altura_chasis_m': float(data.qpos[2])}
        rows.append(row)
        if callback is not None:
            callback(active, frame, row, take_still)
    result = {'mujoco': mujoco.__version__, 'duracion_s': len(rows)/FPS,
              'umbral_apoyo_n': CONTACT_FORCE, 'apoyos_minimos': min(r['apoyos_minimos'] for r in rows),
              'fuerza_minima_n': min(r['fuerza_minima_n'] for r in rows),
              'distancia_apoyo_m': dict(zip('ABC', end_positions)),
              'apoyo_doble_s': dict(zip('ABC', (count/FPS for count in balance))),
              'elevacion_maxima_m': dict(zip('ABC', peaks)),
              'desplazamiento_xyz_m': (data.qpos[:3]-initial).tolist(),
              'altura_minima_m': lowest, 'fuerzas_finales_n': data.sensordata.tolist()}
    return result, rows


def run(output=None, verify=False, alternating=False, model_path=ROOT/'tria.xml', custom_phases=None):
    """Abre el visor, solo verifica los apoyos o graba vídeo, capturas y datos en `output`."""
    model, data = setup(model_path)
    # Las pruebas de marcha pueden reproducir sus fases guardadas.
    phases = custom_phases if custom_phases is not None else (ALTERNATING_PHASES if alternating else PHASES)
    if verify:
        result, _ = report(model, data, phases=phases)
        print(json.dumps(result, indent=2))
        return
    if output is None:
        from mujoco import viewer
        with viewer.launch_passive(model, data) as view:
            deadline = time.monotonic()
            for _ in motion(model, data, phases):
                if not view.is_running():
                    return
                view.sync()
                deadline += 1/FPS
                time.sleep(max(0, deadline-time.monotonic()))
        return
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg is None:
        raise RuntimeError('La grabación requiere FFmpeg en PATH')
    output.mkdir(parents=True, exist_ok=True)
    camera = mujoco.MjvCamera()
    camera.type = mujoco.mjtCamera.mjCAMERA_FREE
    camera.lookat[:] = (0, 0, .097)
    camera.azimuth = -135
    camera.elevation = -26
    camera.distance = .66
    label = 'PASO ALTERNADO' if alternating else 'DESLIZAMIENTO CON APOYO CONTINUO'
    encode = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
              '-pixel_format', 'rgb24', '-video_size', f'{WIDTH}x{HEIGHT}', '-framerate', str(FPS),
              '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output/'tria-mujoco.mp4')]
    with mujoco.Renderer(model, HEIGHT, WIDTH) as renderer, subprocess.Popen(encode, stdin=subprocess.PIPE) as process:
        def capture(active, frame, row, still):
            """Renderiza el fotograma, le añade fase y fuerzas y lo envía a FFmpeg."""
            renderer.update_scene(data, camera=camera)
            rgb = Image.fromarray(renderer.render())
            draw = ImageDraw.Draw(rgb)
            draw.rectangle((0, 0, WIDTH, 76), fill='#111c28')
            draw.rectangle((0, HEIGHT-52, WIDTH, HEIGHT), fill='#111c28')
            name = 'GEKKO' if model_path.name == 'gekko.xml' else 'TRIA'
            draw.text((32, 19), f'{name} / {label} / FASE {LEGS[active][0]}',
                      font=ImageFont.load_default(size=23), fill='#e4f1f5')
            loads = '   '.join(f'{name} {row[f"fuerza_{name.lower()}_n"]:5.1f} N' for name in 'ABC')
            draw.text((32, HEIGHT-38), f"{row['tiempo_s']:5.2f} s   {loads}",
                      font=ImageFont.load_default(size=22), fill='#8bddde')
            process.stdin.write(rgb.tobytes())
            if active == 0 and frame == 0:
                rgb.save(output/'tria-apoyo.png')
            if still:
                rgb.save(output/f'tria-paso-{LEGS[active][0]}.png')

        try:
            result, rows = report(model, data, capture, phases)
        finally:
            process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError('FFmpeg no pudo generar la grabación')
    (output/'resultado.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    with (output/'contactos.csv').open('w', newline='', encoding='utf-8') as file:
        csv_output = csv.DictWriter(file, fieldnames=rows[0])
        csv_output.writeheader()
        csv_output.writerows(rows)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--grabar', type=Path)
    mode.add_argument('--verificar', action='store_true')
    parser.add_argument('--alternado', action='store_true', help='eleva cada brazo con los otros dos como apoyo')
    parser.add_argument('--modelo', type=Path, default=ROOT/'tria.xml')
    args = parser.parse_args()
    run(args.grabar, args.verificar, args.alternado, args.modelo)
