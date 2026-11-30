"""Entrenamiento por bloques con reanudación para el Gekko articulado en Windows."""
import argparse
import ctypes
import json
import msvcrt
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import entrenar_rodadura as roll
from learn import Crawl, episode

ROOT = Path(__file__).resolve().parent
RUN = ROOT/'entrenamientos'
STOP = RUN/'PARAR'
# El checkpoint 75 documenta la identidad del modelo elegido para ambas habilidades.
GEKKO_XML_SHA256 = '0350a695a7735ce7020fd05abb4cf717983d5db61435ff279a8d140098c1a6dc'


def model_identity():
    """Comprueba que el MJCF es el de la generación 75 y devuelve su identidad."""
    digest = roll.model_hash()
    if digest != GEKKO_XML_SHA256:
        raise ValueError('El XML no coincide con el Gekko detallado de la generación 75')
    return dict(modelo=str(roll.MODEL.relative_to(ROOT)),xml_sha256=digest)


def now():
    """Fecha y hora locales con zona, para estados y registros."""
    return datetime.now().astimezone().isoformat(timespec='seconds')


def latest(folder, prefix):
    """La ordenación numérica sigue funcionando al superar los 999 checkpoints."""
    return max(folder.glob(f'{prefix}-*.json'),
               key=lambda p:int(p.stem.split('-')[-1]), default=None)


def load(path):
    """Lee un JSON, admitiendo la marca BOM que escribe PowerShell."""
    return json.loads(path.read_text(encoding='utf-8-sig'))


def march(folder, workers):
    """Transfiere la Q de Tria al Gekko y guarda episodios, semillas y RNG por bloque."""
    previous = latest(folder,'episodios')
    rng = np.random.default_rng(541)
    initial = previous or ROOT/'evidencia/aprendizaje.json'
    state = load(initial)
    if previous and state['xml_sha256'] != roll.model_hash():
        raise ValueError('El modelo de marcha cambió desde el último checkpoint')
    q = np.array(state['q'],dtype=float)
    count = state['episodes'] if previous else 0
    if previous:
        rng.bit_generator.state = state['rng']
    env = Crawl(roll.MODEL)
    history = []
    for index in range(count,count+12):
        # Exploración decreciente con un mínimo para seguir probando acciones.
        epsilon = max(.10,.55/(1+index/400))
        seed = 3_000_000 + index
        history.append(dict(seed=seed,epsilon=epsilon,**episode(env,seed,q,rng,epsilon)))
    # Estas semillas son fijas y separadas de las de entrenamiento.
    checks = [dict(seed=s,**episode(env,s,q)) for s in range(41001,41004)]
    state = dict(episodes=count+len(history),q=q.tolist(),rng=rng.bit_generator.state,
                 train=history,validation=checks,updated=now(),xml_sha256=roll.model_hash())
    dest = folder/f"episodios-{state['episodes']:06}.json"
    roll.save(dest,state)
    return dest,dict(episodios=state['episodes'],retorno_validacion=np.mean([r['reward'] for r in checks]),
                     avance_m=np.mean([r['x_m'] for r in checks]))


def rolling(folder, workers):
    """Continúa exactamente desde el CEM guardado, empezando por la generación 50."""
    previous = latest(folder/'checkpoints','gen') or ROOT/'evidencia/rodadura-rl/checkpoints/gen-050.json'
    state = load(previous)
    roll.OUT = folder
    roll.train(SimpleNamespace(reanudar=previous,generaciones=state['generation']+5,
                               poblacion=state['population'],workers=workers,duracion_prueba=15.,
                               historial_compacto=True))
    dest = latest(folder/'checkpoints','gen')
    result = load(dest)
    return dest,dict(generacion=result['generation'],retorno_validacion=result['history'][-1]['validation'])


def march_video(checkpoint,dest):
    """Ejecuta la Q sin exploración y graba los fotogramas de la marcha a 25 Hz."""
    q = np.array(load(checkpoint)['q'])
    env = Crawl(roll.MODEL)
    camera = roll.video_camera(env.model)
    frames = 0
    with mujoco.Renderer(env.model,480,720) as renderer, subprocess.Popen(
            ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x480',
             '-r','25','-i','-','-c:v','libx264','-pix_fmt','yuv420p',str(dest.with_suffix('.mp4'))],
            stdin=subprocess.PIPE) as proc:
        def capture(model,data):
            """Renderiza un fotograma de marcha y guarda la captura a los 2 s."""
            nonlocal frames
            camera.lookat[:] = [data.qpos[0],data.qpos[1],.16]
            renderer.update_scene(data,camera=camera)
            image = Image.fromarray(renderer.render())
            pen = ImageDraw.Draw(image)
            pen.rectangle((0,0,720,32),fill='#20272a')
            pen.text((14,8),f'Gekko detallado | Marcha | {checkpoint.stem} | {(frames+1)/25:.2f} s',
                     fill='white',font=ImageFont.load_default(size=16))
            proc.stdin.write(image.tobytes())
            if frames == 50:
                image.save(dest.with_suffix('.png'))
            frames += 1
        env.capture = capture
        try:
            result = episode(env,41001,q)
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError('FFmpeg falló al grabar la marcha')
    roll.save(dest.with_suffix('.json'),dict(seed=41001,checkpoint=checkpoint.name,**model_identity(),**result))


def rolling_video(checkpoint,dest):
    """Graba 6 s del checkpoint de rodadura y guarda las métricas de ese ensayo."""
    weights = np.array(load(checkpoint)['weights'])
    wheel = roll.Wheel()
    roll.record(wheel,weights,6.,dest)
    roll.save(dest.with_suffix('.json'),dict(seed=17001,checkpoint=checkpoint.name,**model_identity(),
             **wheel.episode(weights,17001,6.,detailed=True)))


# Cada habilidad ofrece un bloque reanudable y, opcionalmente, una demostración.
TASKS = {'rodadura': (rolling,rolling_video), 'marcha': (march,march_video)}


def replay(name):
    """Reproduce el último checkpoint de la habilidad en una carpeta independiente."""
    model_identity()
    folder = RUN/name
    if name == 'rodadura':
        checkpoint = latest(folder/'checkpoints','gen') or ROOT/'evidencia/rodadura-rl/checkpoints/gen-050.json'
    else:
        checkpoint = latest(folder,'episodios') or ROOT/'evidencia/aprendizaje.json'
    media = RUN/'reproducciones'
    media.mkdir(parents=True,exist_ok=True)
    dest = media/f'{name}-{checkpoint.stem}'
    TASKS[name][1](checkpoint,dest)
    print(dest.with_suffix('.mp4'))


def night(args):
    """Sesión larga: alterna habilidades hasta el plazo o hasta que exista el fichero `PARAR`."""
    identity = model_identity()
    RUN.mkdir(exist_ok=True)
    # Windows libera automáticamente este bloqueo incluso si termina el proceso.
    with (RUN/'sesion.lock').open('a+b') as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            raise SystemExit('Ya hay un entrenamiento en esta carpeta')
        STOP.unlink(missing_ok=True)
        deadline = time.monotonic()+args.horas*3600
        end = (datetime.now().astimezone()+timedelta(hours=args.horas)).isoformat(timespec='seconds')
        state = dict(pid=os.getpid(),inicio=now(),fin_previsto=end,tareas=args.tareas,bloques={},**identity)
        def status(stage,**extra):
            """Publica el estado de la sesión de forma atómica."""
            roll.save(RUN/'estado.json',dict(**state,estado=stage,actualizado=now(),**extra))
        # Evita la suspensión por inactividad solo durante esta ejecución; la pantalla puede apagarse.
        power = ctypes.windll.kernel32.SetThreadExecutionState
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED.
        power(0x80000001)
        next_video = dict.fromkeys(args.tareas,0.)
        try:
            while time.monotonic()<deadline and not STOP.exists():
                for name in args.tareas:
                    if STOP.exists() or time.monotonic()>=deadline:
                        break
                    folder = RUN/name
                    folder.mkdir(exist_ok=True)
                    status('entrenando',tarea=name)
                    block,record = TASKS[name]
                    checkpoint,metrics = block(folder,args.workers)
                    state['bloques'][name] = dict(checkpoint=str(checkpoint.relative_to(ROOT)),**metrics)
                    with (RUN/'historial.jsonl').open('a',encoding='utf-8') as log:
                        log.write(json.dumps(dict(fecha=now(),tarea=name,**state['bloques'][name]))+'\n')
                    if record and time.monotonic()>=next_video[name] and not STOP.exists():
                        status('grabando',tarea=name)
                        media = folder/'videos'
                        media.mkdir(exist_ok=True)
                        try:
                            record(checkpoint,media/checkpoint.stem)
                        except (OSError, RuntimeError) as error:
                            print(f'Grabación de {name}: {error}',flush=True)
                        # Como mucho un vídeo por habilidad y hora.
                        next_video[name] = time.monotonic()+3600
            status('detenido' if STOP.exists() else 'finalizado')
        except BaseException as error:
            status('interrumpido',detalle=repr(error))
            raise
        finally:
            # ES_CONTINUOUS: devuelve a Windows su política de energía.
            power(0x80000000)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--horas',type=float,default=8.)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--tareas',choices=list(TASKS),nargs='+',default=list(TASKS))
    parser.add_argument('--reproducir',choices=list(TASKS))
    args=parser.parse_args()
    if not 0<args.horas or args.workers<1:
        parser.error('La duración y los procesos deben ser positivos')
    if args.reproducir:
        replay(args.reproducir)
    else:
        night(args)
