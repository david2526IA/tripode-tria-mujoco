"""Evalúa la marcha adaptativa durante varios ciclos continuos en MuJoCo."""
import argparse
import json
from pathlib import Path

import numpy as np

from demo import ALTERNATING_PHASES, motion
from entrenar_rodadura import MODEL, ROOT, model_hash, save
from learn import Crawl


def trial(env, weights, seed, cycles):
    """Reinicia una vez y mide qué ocurre al encadenar los ciclos."""
    env.reset(seed)
    shape = np.array(ALTERNATING_PHASES)*weights[:18].reshape(3,6)
    phases = tuple(map(tuple,shape))
    steps = round(weights[-1])
    rows = []
    origin = env.data.qpos[:3].copy()
    for _ in range(cycles):
        start = env.data.qpos[:3].copy()
        weak = frames = 0
        fell = False
        for _,_,support,_,_ in motion(env.model,env.data,phases,physics_steps=steps):
            frames += 1
            weak += support < 2
            fell = bool(env.data.qpos[2] < .10)
            if fell:
                break
        x,y,_ = env.data.qpos[:3]-start
        rows.append(dict(x_m=float(x),y_m=float(y),segundos=frames*steps*env.model.opt.timestep,
                         muestras=frames,menos_de_dos_apoyos=weak,caida=fell))
        if fell:
            break
    x,y,_ = env.data.qpos[:3]-origin
    return dict(seed=seed,x_m=float(x),y_m=float(y),caida=rows[-1]['caida'],ciclos=rows)


def main():
    """Compara la marcha nominal y la del checkpoint en las mismas ocho semillas."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoint',type=Path)
    parser.add_argument('--ciclos',type=int,default=5)
    parser.add_argument('--salida',type=Path,default=ROOT/'salidas/marcha-multiciclo/evaluacion.json')
    args = parser.parse_args()
    if args.ciclos < 1:
        parser.error('Usa al menos un ciclo')
    checkpoint = json.loads(args.checkpoint.read_text(encoding='utf-8'))
    if checkpoint['xml_sha256'] != model_hash():
        raise ValueError('El checkpoint corresponde a otro modelo')
    env = Crawl(MODEL)
    weights = np.array(checkpoint['pesos'])
    seeds = range(51001,51009)
    # Estas semillas son nuevas para ambas marchas y se mantienen pareadas.
    nominal = np.array([*np.ones(18),20.])
    result = dict(checkpoint=str(args.checkpoint),xml_sha256=model_hash(),ciclos=args.ciclos,
                  nominal=[trial(env,nominal,s,args.ciclos) for s in seeds],
                  adaptativa=[trial(env,weights,s,args.ciclos) for s in seeds])
    args.salida.parent.mkdir(parents=True,exist_ok=True)
    save(args.salida,result)
    for name in ('nominal','adaptativa'):
        runs = result[name]
        print(name,'avance medio:',np.mean([r['x_m'] for r in runs]),
              'deriva absoluta media:',np.mean([abs(r['y_m']) for r in runs]),
              'caídas:',sum(r['caida'] for r in runs))


if __name__ == '__main__':
    main()
