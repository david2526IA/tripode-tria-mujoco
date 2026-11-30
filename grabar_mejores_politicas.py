"""Graba la marcha y la rodadura seleccionadas a su velocidad de simulación."""
import argparse
import json
from pathlib import Path
import subprocess

import mujoco
import numpy as np
from PIL import Image, ImageDraw

from demo import ALTERNATING_PHASES, motion
from entrenar_rodadura import MODEL, ROOT, Wheel, model_hash, record, save, video_camera
from learn import Crawl


def load(path):
    """Lee un checkpoint y rechaza los obtenidos con otro modelo."""
    checkpoint = json.loads(path.read_text(encoding='utf-8'))
    if checkpoint['xml_sha256'] != model_hash():
        raise ValueError(f'El modelo no coincide con el checkpoint {path}')
    return checkpoint


def walk_video(weights, seed, dest):
    """Graba un ciclo sin mover la cámara y respeta el tiempo físico de cada muestra."""
    steps = round(weights[-1])
    phases = tuple(map(tuple,np.array(ALTERNATING_PHASES)*weights[:18].reshape(3,6)))
    env = Crawl(MODEL)
    env.reset(seed)
    camera = video_camera(env.model)
    fps = 1/(steps*env.model.opt.timestep)
    with mujoco.Renderer(env.model,480,720) as renderer, subprocess.Popen(
            ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x480',
             '-r',str(fps),'-i','-','-vf','fps=30','-c:v','libx264','-pix_fmt','yuv420p',
             str(dest.with_suffix('.mp4'))],stdin=subprocess.PIPE) as proc:
        for i,_ in enumerate(motion(env.model,env.data,phases,physics_steps=steps)):
            camera.lookat[:] = [.07,0,.14]
            renderer.update_scene(env.data,camera=camera)
            image = Image.fromarray(renderer.render())
            draw = ImageDraw.Draw(image)
            draw.rectangle((0,0,720,32),fill='#20272a')
            x = env.data.qpos[0]-env.origin[0]
            draw.text((12,9),f'Marcha adaptativa v2 | {(i+1)/fps:.2f} s | Avance {100*x:.1f} cm',fill='white')
            proc.stdin.write(image.tobytes())
            if i == 150:
                image.save(dest.with_suffix('.png'))
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('FFmpeg no pudo grabar la marcha')


def main():
    """Graba el ensayo mediano de la marcha y de la rodadura indicadas, con su resumen."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('marcha',type=Path)
    parser.add_argument('rodadura',type=Path)
    args = parser.parse_args()
    march,roll = load(args.marcha),load(args.rodadura)
    out = ROOT/'salidas'/'mejores-politicas'
    out.mkdir(parents=True,exist_ok=True)
    eval_march = json.loads(args.marcha.with_name('evaluacion.json').read_text(encoding='utf-8'))
    if eval_march['generacion'] != march['generacion']:
        raise ValueError('La evaluación de marcha debe corresponder al checkpoint')
    # La mediana inferior por avance representa cada lote sin escoger su mejor resultado.
    tests = eval_march['adaptativa']
    walk = sorted(tests,key=lambda r:r['avance_m'])[(len(tests)-1)//2]
    walk_video(np.array(march['pesos']),walk['seed'],out/f"marcha-v2-{march['generacion']:03}")
    wheel = Wheel()
    weights = np.array(roll['weights'])
    trials = [dict(seed=s,**wheel.episode(weights,s,6.,detailed=True)) for s in range(17001,17009)]
    typical = sorted(trials,key=lambda r:r['x_m'])[(len(trials)-1)//2]
    record(wheel,weights,6.,out/f"rodadura-{roll['generation']}",typical['seed'])
    save(out/'resumen.json',dict(marcha_checkpoint=str(args.marcha),rodadura_checkpoint=str(args.rodadura),
         xml_sha256=model_hash(),marcha_video=walk,rodadura_video=typical,rodadura_ensayos=trials,
         puntuacion_validacion=roll['history'][-1]['validation']))


if __name__ == '__main__':
    main()
