"""Q-learning sobre maniobras de apoyo ejecutadas por MuJoCo."""

import argparse
import json
from pathlib import Path

import mujoco
import numpy as np

from demo import PHASES, ROOT, motion

# Acciones: cuatro amplitudes de avance y una maniobra conservadora.
ADVANCE_FACTORS = (.6, 1., 1.25, 1.6)
CAUTIOUS = (.024, .003, .015, .012, .003, -.004)
ACTIONS = (*ADVANCE_FACTORS, 'cauto')


class Crawl:
    """Entorno de aprendizaje: cada acción es un paso de un brazo con una variante de la maniobra."""
    def __init__(self, model_path=ROOT/'tria.xml', capture=None):
        """`capture(model, data)` se llama en cada muestra, para grabar sin alterar el ensayo."""
        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.capture = capture
        self.data = mujoco.MjData(self.model)
        self.ground_and_feet = [self.model.geom(name).id for name in ('floor', 'foot_A', 'foot_B', 'foot_C')]

    def reset(self, seed):
        """Fricción y postura inicial aleatorias según la semilla, con asentamiento previo."""
        rng = np.random.default_rng(seed)
        self.model.geom_friction[self.ground_and_feet, 0] = rng.uniform(.82, 1.14)
        mujoco.mj_resetDataKeyframe(self.model, self.data, self.model.key('apoyo').id)
        # El Gekko incorpora tres torsiones adicionales al esqueleto inicial de Tria.
        self.data.qpos[7:] += rng.normal(0, .007, self.model.nq-7)
        mujoco.mj_step(self.model, self.data, nstep=750)
        self.origin = self.data.qpos[:3].copy()

    def observe(self, phase):
        """Estado discreto: fase del ciclo y deriva lateral (izquierda, centro o derecha, ±2 mm)."""
        lateral = self.data.qpos[1]-self.origin[1]
        return phase, int(np.digitize(lateral, [-.002, .002]))

    def step(self, phase, action):
        """Ejecuta la acción en la fase indicada y devuelve `(recompensa, apoyos mínimos, caída)`."""
        previous = self.data.qpos[:3].copy()
        advance, *shape = PHASES[phase]
        tuning = CAUTIOUS if action == len(ADVANCE_FACTORS) else (advance*ADVANCE_FACTORS[action], *shape)
        minimum = 3
        weak_frames = 0
        fell = False
        for _, _, support, _, _ in motion(self.model, self.data, (tuning,), start=phase):
            if self.capture is not None:
                self.capture(self.model,self.data)
            minimum = min(minimum, support)
            weak_frames += support < 3
            if self.data.qpos[2] < .1:
                # El chasis por debajo de 10 cm se considera una caída.
                fell = True
                break
        displacement = self.data.qpos[:3]-previous
        # Premia avanzar sin derivar; penaliza perder apoyos y, sobre todo, caer.
        reward = (100*(displacement[0]-.6*abs(displacement[1]))
                  - .08*weak_frames - .7*(minimum < 3) - 5*fell)
        return float(reward), minimum, fell


def episode(env, seed, q=None, rng=None, epsilon=0):
    """Un ciclo de tres fases.

    Sin tabla `q` usa la maniobra nominal; con `rng` explora (epsilon voraz) y actualiza la tabla.
    """
    env.reset(seed)
    total = 0.0
    minimum = 3
    for phase in range(3):
        state = env.observe(phase)
        if q is None:
            action = 1
        elif rng is not None and rng.random() < epsilon:
            action = int(rng.integers(len(ACTIONS)))
        else:
            action = int(np.argmax(q[state]))
        reward, support, fell = env.step(phase, action)
        total += reward
        minimum = min(minimum, support)
        if rng is not None:
            # Actualización de Q (tasa 0,24 y descuento 0,9); sin futuro al terminar o caer.
            target = reward if fell or phase == 2 else reward + .9*float(q[env.observe(phase+1)].max())
            q[state][action] += .24*(target-q[state][action])
        if fell:
            break
    return {'reward': total, 'x_m': float(env.data.qpos[0]-env.origin[0]),
            'minimum_support': minimum, 'fell': fell}


def train(episodes, output):
    """Q-learning y comparación con la marcha nominal en doce semillas reservadas."""
    env = Crawl()
    rng = np.random.default_rng(41)
    q = np.zeros((3, 3, len(ACTIONS)))
    history = []
    for i in range(episodes):
        # La exploración baja linealmente de 0,7 a 0,1.
        epsilon = .1 + .6*(1-i/max(episodes-1, 1))
        history.append(episode(env, i, q, rng, epsilon)['reward'])
    seeds = range(200_000, 200_012)
    baseline = [episode(env, seed) for seed in seeds]
    learned = [episode(env, seed, q) for seed in seeds]

    def metrics(rows):
        """Resumen de un lote de ensayos."""
        return {'mean_forward_m': float(np.mean([r['x_m'] for r in rows])),
                'mean_reward': float(np.mean([r['reward'] for r in rows])),
                'all_three_support': sum(r['minimum_support'] == 3 for r in rows),
                'falls': sum(r['fell'] for r in rows)}

    result = {'episodes': episodes, 'search_seed': 41, 'actions': ACTIONS,
              'test_seeds': list(seeds), 'q': q.tolist(), 'rewards': history,
              'baseline': metrics(baseline), 'learned': metrics(learned),
              'baseline_runs': baseline, 'learned_runs': learned}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: result[key] for key in ('episodes','baseline','learned')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episodios', type=int, default=140)
    parser.add_argument('--salida', type=Path, default=ROOT/'evidencia'/'aprendizaje.json')
    args = parser.parse_args()
    if args.episodios < 1:
        parser.error('se requiere al menos un episodio')
    train(args.episodios, args.salida)
