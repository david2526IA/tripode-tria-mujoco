"""Entrena pasos alternos y cadencia con el mismo Gekko de 12 actuadores."""
import argparse
import json
import os

import numpy as np

from demo import ALTERNATING_PHASES, motion
from entrenar_rodadura import MODEL, ROOT, model_hash, save
from learn import Crawl

OUT = ROOT/'salidas'/'marcha-adaptativa'


def score(env, params, seed, reward_v2=False):
    """Evalúa un ciclo completo. El tiempo real depende de la cadencia elegida."""
    env.reset(seed)
    # 18 multiplicadores de forma (3 fases × 6) y, al final, los pasos de física por muestra.
    phases = tuple(map(tuple,np.array(ALTERNATING_PHASES)*params[:18].reshape(3,6)))
    steps = int(round(params[-1]))
    weak = frames = 0
    half_x = env.origin[0]
    for _,_,contacts,_,_ in motion(env.model,env.data,phases,physics_steps=steps):
        weak += contacts < 2
        frames += 1
        # Mitad del ciclo (3 fases de 123 muestras), para medir el avance de cada mitad.
        if frames == 185:
            half_x = float(env.data.qpos[0])
        if env.data.qpos[2] < .10:
            break
    elapsed = frames*steps*env.model.opt.timestep
    x,y,_ = env.data.qpos[:3]-env.origin
    fell = bool(env.data.qpos[2] < .10)
    reward = (x-.6*abs(y))/elapsed - .15*weak/frames - .4*fell
    if reward_v2:
        # Combina velocidad y avance neto. Reparte el progreso entre ambas mitades.
        first_half = half_x-env.origin[0]
        second_half = x-first_half
        terms = dict(velocidad=float(x/elapsed),avance=float(.20*x),
                     continuidad=float(.25*min(first_half,second_half)),
                     deriva=float(-.8*abs(y)/elapsed),apoyos=-.23*weak/frames,
                     caida=-.6*fell)
        reward = sum(terms.values())
    else:
        terms = {}
    return dict(seed=seed,avance_m=float(x),deriva_m=float(y),segundos=elapsed,
                velocidad_m_s=float(x/elapsed),fraccion_menos_de_dos_apoyos=weak/frames,
                caida=fell,recompensa=float(reward),terminos=terms)


def train(generations, reward_v2=False, seed_checkpoint=None):
    """Optimiza por entropía cruzada. La media, dispersión y RNG permiten reanudar."""
    OUT.mkdir(parents=True,exist_ok=True)
    env = Crawl(MODEL)
    checkpoints = sorted(OUT.glob('gen-*.json'),key=lambda p:int(p.stem.split('-')[-1]))
    rng = np.random.default_rng(804)
    initial = np.array([*np.ones(18),20.])
    best,mean,sigma = initial.copy(),initial.copy(),np.array([*.30*np.ones(18),4.])
    start = 0
    reference = initial
    if seed_checkpoint:
        state = json.loads(seed_checkpoint.read_text())
        if state['xml_sha256'] != model_hash():
            raise ValueError('El checkpoint inicial corresponde a otro modelo')
        reference = np.array(state['pesos'])
        best,mean = reference.copy(),reference.copy()
    if checkpoints:
        state = json.loads(checkpoints[-1].read_text())
        if state['xml_sha256'] != model_hash():
            raise ValueError('El checkpoint corresponde a otro modelo')
        best,mean,sigma = (np.array(state[k]) for k in ('pesos','media','sigma'))
        rng.bit_generator.state = state['rng']
        start = state['generacion']
    validation = (48101,48102,48103)

    def measure(parameters,seeds):
        """Ensayos de unos mismos parámetros en varias semillas."""
        return [score(env,parameters,s,reward_v2) for s in seeds]

    def average(trials):
        """Retorno medio de un lote de ensayos."""
        return float(np.mean([r['recompensa'] for r in trials]))

    for i in range(start+1,start+generations+1):
        # Cada candidato tiene dos ensayos y los mejores se comprueban en semillas fijas.
        population = rng.normal(mean,sigma,(16,len(mean)))
        # Multiplicadores entre 0,35 y 2,4; cadencia entre 5 y 24 pasos por muestra.
        population = np.clip(population,[*.35*np.ones(18),5],[*2.4*np.ones(18),24])
        population[0] = best
        seeds = (50000+2*i,50001+2*i)
        trials = [measure(p,seeds) for p in population]
        elite = population[np.argsort([average(t) for t in trials])[-4:]]
        mean = elite.mean(axis=0)
        sigma = np.maximum([*.06*np.ones(18),1.],.35*sigma+.65*elite.std(axis=0))
        finalist = [best,*elite]
        checks = [measure(p,validation) for p in finalist]
        index = int(np.argmax([average(t) for t in checks]))
        best = finalist[index]
        save(OUT/f'gen-{i:05}.json',dict(generacion=i,xml_sha256=model_hash(),
             recompensa='v2' if reward_v2 else 'original',
             pesos=best.tolist(),media=mean.tolist(),sigma=sigma.tolist(),rng=rng.bit_generator.state,
             poblacion=population.tolist(),ensayos=trials,validacion=checks[index]))
        print(f'Generación {i}: retorno de validación {average(checks[index]):.4f}',flush=True)
    reserved = range(49001,49007)
    save(OUT/'evaluacion.json',dict(generacion=start+generations,
         alternada_nominal=measure(initial,reserved),punto_de_partida=measure(reference,reserved),
         adaptativa=measure(best,reserved)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--generaciones',type=int,default=12)
    parser.add_argument('--recompensa-v2',action='store_true',help='Entrena con avance sostenido y más peso en apoyos')
    args = parser.parse_args()
    if args.generaciones < 1:
        parser.error('Indica al menos una generación')
    seed_checkpoint = None
    if args.recompensa_v2:
        seed_checkpoint = OUT/'gen-00043.json'
        OUT = ROOT/'salidas'/'marcha-adaptativa-v2'
    OUT.mkdir(parents=True,exist_ok=True)
    # Impide que dos sesiones escriban sobre la misma secuencia de checkpoints.
    with (OUT/'sesion.lock').open('a+b') as handle:
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            parser.exit(1,'Ya hay una marcha adaptativa entrenando.\n')
        train(args.generaciones,args.recompensa_v2,seed_checkpoint)
