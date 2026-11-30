"""Busca una marcha más rápida en el Gekko detallado y valida semillas reservadas."""
import numpy as np

from demo import PHASES, ALTERNATING_PHASES, motion, run
from entrenar_rodadura import MODEL, ROOT, save
from learn import Crawl


def trial(env, seed, phases, required_support):
    """Mide un ciclo completo con fricción y pose inicial perturbadas."""
    env.reset(seed)
    minimum = 3
    for _, _, support, _, _ in motion(env.model,env.data,phases):
        minimum = min(minimum,support)
        if env.data.qpos[2] < .10:
            break
    fell = bool(env.data.qpos[2] < .10)
    x,y,_ = env.data.qpos[:3]-env.origin
    return dict(seed=seed,x_m=float(x),y_m=float(y),apoyos_minimos=minimum,caida=fell,
                retorno=float(x-.6*abs(y)-.15*(minimum<required_support)-.5*fell))


def main():
    """Búsqueda aleatoria de 50 formas de paso, comparación en semillas reservadas y vídeo."""
    env = Crawl(MODEL)
    rng = np.random.default_rng(714)
    candidates = [PHASES,ALTERNATING_PHASES]
    for _ in range(50):
        # Explora, por fase, amplitud del paso, transferencia, descenso y elevación.
        shape = np.array(ALTERNATING_PHASES)*rng.uniform(.60,1.55,(3,6))
        candidates.append(tuple(map(tuple,shape)))
    # Permite levantar una mano a la vez y penaliza cualquier apoyo inferior a dos.
    scores = [np.mean([trial(env,s,p,2)['retorno'] for s in (45001,45002)]) for p in candidates]
    best = candidates[int(np.argmax(scores))]
    seeds = range(46001,46007)
    dest = ROOT/'salidas'/'marcha-rapida'
    dest.mkdir(parents=True,exist_ok=True)
    save(dest/'comparacion.json',dict(fases=best,retornos_busqueda=scores,
         referencia=[trial(env,s,PHASES,2) for s in seeds],
         marcha_rapida=[trial(env,s,best,2) for s in seeds]))
    run(dest,alternating=True,model_path=MODEL,custom_phases=best)


if __name__ == '__main__':
    main()
