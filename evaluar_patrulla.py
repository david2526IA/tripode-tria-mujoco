"""Evalúa la rodadura hacia una baliza en un pasillo virtual de MuJoCo."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from entrenar_rodadura import MODEL, ROOT, Wheel, model_hash, record, save

# Semillas reservadas para este ensayo. CEM usa otras para seleccionar la política.
SEEDS = tuple(range(27501, 27509))
DURATION = 6.0
GOAL_X = 1.0
HALF_WIDTH = 0.20


def evaluate(wheel, weights, seed, detailed=True):
    """Comprueba si llega a un metro sin que el centro salga del pasillo al avanzar."""
    trace = []
    origin = None

    def measure(_, data):
        """Guarda la posición horizontal respecto al primer fotograma."""
        nonlocal origin
        if origin is None:
            origin = data.qpos[:2].copy()
        trace.append(data.qpos[:2].copy()-origin)

    # detailed integra los contactos a 500 Hz. El recorrido se muestrea a 25 Hz.
    result = wheel.episode(weights, seed, DURATION, capture=measure, detailed=detailed)
    points = np.array(trace)
    reached = np.flatnonzero(points[:,0] >= GOAL_X)
    last = int(reached[0]) if reached.size else len(points)-1
    drift = float(np.max(np.abs(points[:last+1,1])))
    return dict(seed=seed, meta_alcanzada=bool(reached.size), dentro_del_pasillo=drift <= HALF_WIDTH,
                exito=bool(reached.size and drift <= HALF_WIDTH),
                deriva_maxima_antes_meta_m=drift,progreso_maximo_m=float(max(points[:,0])),**result)


def patrol_return(wheel, weights, seeds):
    """Premia llegar a la meta y penaliza la deriva máxima, incluso si vuelve al centro."""
    trials = [evaluate(wheel,weights,seed,detailed=False) for seed in seeds]
    return float(np.mean([min(1.,t['progreso_maximo_m']) + .5*t['exito']
                          - 2.*t['deriva_maxima_antes_meta_m'] for t in trials]))


def train(wheel, initial, output, generations, provenance):
    """Ajusta por CEM los pesos de rodadura para el recorrido recto."""
    rng = np.random.default_rng(73)
    mean, best = initial.copy(),initial.copy()
    sigma = np.full(initial.shape,.15)
    valid = (27601,27602,27603,27604)
    best_score = patrol_return(wheel,best,valid)
    for generation in range(1,generations+1):
        # Las semillas de búsqueda cambian por generación y se comparten en la población.
        seeds = (29000+2*generation,29001+2*generation)
        population = rng.normal(mean,sigma,(20,*mean.shape))
        population[0] = best
        scores = np.array([patrol_return(wheel,w,seeds) for w in population])
        elite = population[np.argsort(scores)[-4:]]
        mean = elite.mean(axis=0)
        sigma = np.maximum(.035,.35*sigma+.65*elite.std(axis=0))
        validation = patrol_return(wheel,elite[-1],valid)
        if validation > best_score:
            best,best_score = elite[-1].copy(),validation
        save(output/f'patrulla-gen-{generation:03}.json',
             dict(**provenance,generation=generation,weights=best.tolist(),mean=mean.tolist(),
                  sigma=sigma.tolist(),rng=rng.bit_generator.state,train_seeds=seeds,
                  train_returns=scores.tolist(),validation_seeds=valid,validation_return=best_score))
    return best


def main(args):
    """Evalúa un checkpoint en el pasillo y, si se pide, lo ajusta y graba el caso más difícil."""
    raw = args.checkpoint.read_bytes()
    checkpoint = json.loads(raw)
    if checkpoint['xml_sha256'] != model_hash():
        raise ValueError('El checkpoint corresponde a otro modelo de MuJoCo')
    weights = np.array(checkpoint['weights'])
    wheel = Wheel()
    trials = [evaluate(wheel,weights,seed) for seed in SEEDS]
    output = args.salida
    output.mkdir(parents=True,exist_ok=True)
    result = dict(checkpoint=args.checkpoint.name,generacion=checkpoint['generation'],
                  checkpoint_sha256=hashlib.sha256(raw).hexdigest(),
                  modelo=str(MODEL.relative_to(ROOT)),xml_sha256=model_hash(),
                  duracion_s=DURATION,meta_x_m=GOAL_X,semiancho_m=HALF_WIDTH,
                  exitos=sum(t['exito'] for t in trials),ensayos=trials)
    if args.entrenar:
        provenance = dict(rodadura_origen=checkpoint['generation'],origen_sha256=result['checkpoint_sha256'],
                          xml_sha256=result['xml_sha256'])
        weights = train(wheel,weights,output,args.entrenar,provenance)
        trials = [evaluate(wheel,weights,seed) for seed in SEEDS]
        result['politica_pasillo'] = dict(generaciones=args.entrenar,exitos=sum(t['exito'] for t in trials),
                                         ensayos=trials)
    save(output/'patrulla.json',result)
    print(f"Generación {result['generacion']}: {result['exitos']}/{len(trials)} trazados dentro del pasillo.")
    if args.entrenar:
        print(f"Política de pasillo: {result['politica_pasillo']['exitos']}/{len(trials)}.")
    if args.video:
        # Escoge el fallo con mayor deriva. Si todos pasan, muestra el más cercano al límite.
        trial = max(trials,key=lambda t:(not t['exito'],t['deriva_maxima_antes_meta_m']))
        record(wheel,weights,DURATION,output/f"patrulla-{trial['seed']}",seed=trial['seed'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoint',type=Path,help='JSON gen-NNN con los pesos y huella del MJCF')
    parser.add_argument('--salida',type=Path,default=ROOT/'salidas/patrulla-mgs4')
    parser.add_argument('--video',action='store_true',help='Graba el caso más difícil del lote')
    parser.add_argument('--entrenar',type=int,default=0,help='Generaciones CEM para mantener el rumbo')
    args = parser.parse_args()
    if args.entrenar < 0:
        parser.error('--entrenar debe ser cero o positivo')
    main(args)
