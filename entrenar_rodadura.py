"""RL de política compartida por brazo para rodadura en plano. Unidades SI."""
import argparse
import json
import hashlib
import platform
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

ROOT = Path(__file__).resolve().parent
MODEL = ROOT/'salidas/gekko-detallado/gekko.xml'
OUT = ROOT/'salidas/rodadura-rl'
OFFSETS = np.arange(3)*2*np.pi/3
# Pasos de física por cada consigna (20 ms).
STEPS = 10
INIT = np.array([0., .15, 1.25, -1.48])
# Al iniciar CEM solo son no nulos el sesgo y los dos coeficientes gravitatorios.
# El muestreo también explora los dos coeficientes de reloj y el de inclinación.
CENTER = np.array([[0., .45, -.25], [.15,.25,.25], [1.25,.65,.45], [-1.48,.2,.2]])
SIGMA = np.array([[.5,.55,.55],[.55,.55,.55],[.45,.65,.65],[.45,.5,.5]])


class Wheel:
    """Un modelo por proceso para mantener independientes los contactos y el estado."""
    def __init__(self):
        """Carga el modelo y localiza chasis, suelo, carcasa y las tres manos."""
        self.m = mujoco.MjModel.from_xml_path(str(MODEL))
        self.d = mujoco.MjData(self.m)
        self.base = self.m.body('base').id
        self.floor = self.m.geom('floor').id
        self.shell = self.m.geom('carcasa').id
        self.hands = {self.m.geom('foot_'+a).id:i for i,a in enumerate('ABC')}
        self.velocity = np.zeros(6)
        self.force = np.zeros(6)

    def command(self, values):
        """Reparte una matriz 3×4 (brazo × articulación) entre los doce actuadores."""
        # En el MJCF los nueve servos principales preceden a las tres torsiones.
        self.d.ctrl[:9] = values[:,:3].ravel()
        self.d.ctrl[9:] = values[:,3]

    def reset(self, seed):
        """Coloca la esfera de canto y en reposo, con fase, inclinación y fricción según la semilla."""
        m,d = self.m,self.d
        rng = np.random.default_rng(seed)
        mujoco.mj_resetData(m,d)
        # La esfera parte de canto y en reposo, con tres radios separados 120 grados.
        phase = rng.uniform(-.10,.10)
        tilt = -np.pi/2 + rng.uniform(-.045,.045)
        c,s = np.cos(tilt/2),np.sin(tilt/2)
        a,b = np.cos(phase/2),np.sin(phase/2)
        # Cuaternión: giro `phase` sobre Z propio e inclinación `tilt` sobre X (cerca de -90 grados).
        d.qpos[:7] = [0,0,.27,c*a,s*a,-s*b,c*b]
        d.qpos[7:] = np.tile(INIT[[0,1,3,2]],3)
        self.command(np.tile(INIT,(3,1)))
        m.geom_friction[[self.floor,*self.hands],0] = rng.uniform(.85,1.1)
        # Sitúa la primera geometría de apoyo a 0,5 mm del plano sin lanzar el robot.
        d.qpos[2] = 0.
        mujoco.mj_forward(m,d)
        depth = min(c.dist for c in d.contact if self.floor in (c.geom1,c.geom2))
        d.qpos[2] = .0005-depth
        mujoco.mj_forward(m,d)

    def episode(self, weights, seed, duration, capture=None, detailed=False, locked=None):
        """Ejecuta una trayectoria completa y devuelve magnitudes físicas y retorno terminal."""
        self.reset(seed)
        m,d = self.m,self.d
        origin = d.qpos[:3].copy()
        dt = m.opt.timestep*STEPS
        impulse = np.zeros(3)
        shell_time = angle = contact_angle = 0.
        midpoint_x = origin[0]
        for k in range(round(duration/dt)):
            orientation = d.xmat[self.base].reshape(3,3)
            vertical = orientation[2,:2]
            phase = OFFSETS-np.arctan2(vertical[1],vertical[0])
            if weights is not None:
                # Las tres manos comparten 24 pesos. El desfase radial identifica cada brazo.
                clock = OFFSETS + k*dt*6.
                features = np.column_stack((np.ones(3),np.cos(phase),np.sin(phase),
                                            np.cos(clock),np.sin(clock),np.full(3,orientation[2,2])))
                values = np.clip(features @ weights.T,[-.95,-1.75,.15,-2],[.95,1.15,2.2,2])
                if locked is not None:
                    values[locked] = INIT
                self.command(values)
            # Evaluación final a cada paso del solver. Entrenamiento a 50 Hz.
            stride = 1 if detailed else STEPS
            for _ in range(STEPS//stride):
                mujoco.mj_step(m,d,nstep=stride)
                mujoco.mj_objectVelocity(m,d,mujoco.mjtObj.mjOBJ_BODY,self.base,self.velocity,0)
                angle += self.velocity[1]*m.opt.timestep*stride
                shell_touch = False
                for j,contact in enumerate(d.contact):
                    if self.floor not in (contact.geom1,contact.geom2):
                        continue
                    other = contact.geom2 if contact.geom1==self.floor else contact.geom1
                    shell_touch |= other==self.shell
                    if other in self.hands:
                        mujoco.mj_contactForce(m,d,j,self.force)
                        fx = contact.frame.reshape(3,3)[:,0] @ self.force[:3]
                        # MuJoCo expresa la fuerza sobre geom2 en el marco local del contacto.
                        if contact.geom2==self.floor:
                            fx = -fx
                        impulse[self.hands[other]] += max(0.,fx)*m.opt.timestep*stride
                shell_time += shell_touch*m.opt.timestep*stride
                contact_angle += shell_touch*self.velocity[1]*m.opt.timestep*stride
            if k+1 == round(duration/dt)//2:
                midpoint_x = float(d.qpos[0])
            if capture and k%2==0:
                capture(m,d)
        x,y,_ = d.qpos[:3]-origin
        # El avance y el giro deben coincidir. Se premia el brazo con menor impulso.
        score = min(x,.17*angle) + .22*x + .035*angle - .42*abs(y) + .07*min(impulse.min(),2.) + .15*min(shell_time,1.)
        return dict(reward=float(score),x_m=float(x),y_m=float(y),vueltas=float(angle/(2*np.pi)),
                    impulso_positivo_x_Ns=impulse.tolist(),contacto_carcasa_s=float(shell_time),vueltas_en_contacto=float(contact_angle/(2*np.pi)),
                    avance_segunda_mitad_m=float(d.qpos[0]-midpoint_x))


def init_worker():
    """Carga el MJCF una sola vez por proceso de evaluación."""
    global env
    env = Wheel()


def sample(job):
    """Conserva los episodios individuales, incluso cuando el optimizador usa su media."""
    weights,seeds,duration = job
    return [env.episode(weights,s,duration) for s in seeds]


def average_returns(runs):
    """Valora cada política frente a las mismas condiciones de la generación."""
    return np.array([np.mean([episode['reward'] for episode in trials]) for trials in runs])


def save(path, value):
    """Reemplazo atómico para evitar checkpoints parciales si el usuario interrumpe."""
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(path)


def model_hash():
    """SHA-256 del MJCF: liga cada checkpoint al modelo con el que se obtuvo."""
    return hashlib.sha256(MODEL.read_bytes()).hexdigest()


def train(args):
    """Aprende los pesos por CEM y guarda el estado tras seleccionar la política validada."""
    OUT.mkdir(parents=True,exist_ok=True)
    checkpoints = OUT/'checkpoints'
    checkpoints.mkdir(exist_ok=True)
    rng = np.random.default_rng(142)
    mean = np.column_stack((CENTER,np.zeros((4,3))))
    sigma = np.column_stack((SIGMA,np.full((4,3),.75)))
    best = None
    best_value = -np.inf
    history = []
    start = 0
    if args.reanudar:
        state = json.loads(args.reanudar.read_text())
        if state['xml_sha256'] != model_hash() or state['population'] != args.poblacion:
            raise ValueError('Para reanudar, usa el mismo modelo y tamaño de población')
        mean,sigma,best = (np.array(state[name]) for name in ('mean','sigma','weights'))
        rng.bit_generator.state = state['rng']
        history,start = state['history'],state['generation']
    if (checkpoints/f'gen-{start+1:03}.json').exists():
        raise FileExistsError('El destino contiene esa generación. Elige otra --salida o reanuda desde el último checkpoint')
    if start >= args.generaciones:
        raise ValueError('--generaciones debe superar la generación del checkpoint')
    save(OUT/'configuracion.json',dict(seed=142,population=args.poblacion,generations=args.generaciones,
         resume=str(args.reanudar) if args.reanudar else None,workers=args.workers,
         python=platform.python_version(),numpy=np.__version__,mujoco=mujoco.__version__,
         xml_sha256=model_hash(),train_s=3.6,validation_s=6.,test_s=args.duracion_prueba))
    with ProcessPoolExecutor(max_workers=args.workers,initializer=init_worker) as pool:
        for i in range(start,args.generaciones):
            # Método de entropía cruzada: muestreo, evaluación común y ajuste sobre la élite.
            policies = rng.normal(mean,sigma,(args.poblacion,*mean.shape))
            policies[0] = mean
            if best is not None:
                policies[1] = best
            seeds = [2*i,2*i+1]
            trials = list(pool.map(sample,[(w,seeds,3.6) for w in policies]))
            rewards = average_returns(trials)
            elite = policies[np.argsort(rewards)[-max(3,args.poblacion//5):]]
            mean = elite.mean(0)
            # Suavizado de la dispersión, con un mínimo para que la búsqueda no se colapse.
            sigma = np.maximum(.12, .25*sigma+.75*elite.std(0))
            candidates = [elite[-1],mean] + ([] if best is None else [best])
            valid_seeds = [8101,8102,8103]
            # Las condiciones de validación son constantes para comparar generaciones.
            valid_trials = list(pool.map(sample,[(w,valid_seeds,6.) for w in candidates]))
            validation = average_returns(valid_trials)
            idx = int(np.argmax(validation))
            best,best_value = candidates[idx].copy(),validation[idx]
            history.append(dict(generation=i+1,train=float(rewards.max()),train_mean=float(rewards.mean()),validation=float(best_value)))
            # En sesiones largas cada generación conserva su propia fila. Así el espacio
            # crece de forma lineal y la reanudación mantiene el mismo estado de CEM.
            if getattr(args,'historial_compacto',False):
                history = history[-1:]
            # Archivo autosuficiente para auditar cada episodio o continuar la búsqueda.
            save(checkpoints/f'gen-{i+1:03}.json',dict(generation=i+1,weights=best.tolist(),
                 mean=mean.tolist(),sigma=sigma.tolist(),rng=rng.bit_generator.state,
                 population=args.poblacion,history=history,xml_sha256=model_hash(),
                 train_seeds=seeds,policies=policies.tolist(),train_runs=trials,
                 validation_seeds=valid_seeds,candidates=[w.tolist() for w in candidates],
                 validation_runs=valid_trials,selected=idx))
            save(OUT/'politica.json',dict(weights=best.tolist(),history=history))
            print(f'{i+1}/{args.generaciones} validacion {best_value:.3f}',flush=True)


def evaluate(video, duration):
    """Ocho semillas reservadas. Las ablaciones fijan consignas, no bloquean juntas."""
    wheel = Wheel()
    w = np.array(json.loads((OUT/'politica.json').read_text())['weights'])
    result = {}
    for mode,weights,locked in [('aprendida',w,None),('fija',None,None)]+[(f'fijo_{a}',w,i) for i,a in enumerate('ABC')]:
        result[mode] = [dict(seed=s,**wheel.episode(weights,s,duration,detailed=True,locked=locked)) for s in range(17001,17009)]
    save(OUT/'evaluacion.json',result)
    if video:
        record(wheel,w,duration,OUT/'rodadura')


def video_camera(model):
    """Encuadre y suelo comunes para comparar marcha y rodadura."""
    # Aclara el tablero para distinguir los dedos oscuros del suelo durante el giro.
    grid = model.texture('grid').id
    start = model.tex_adr[grid]
    size = model.tex_width[grid]*model.tex_height[grid]*model.tex_nchannel[grid]
    pixels = model.tex_data[start:start+size].reshape(-1,3)
    dark = pixels[:,0] == pixels[:,0].min()
    pixels[dark],pixels[~dark] = [178,179,175],[222,218,208]
    model.mat_texid[model.material('floor').id,int(mujoco.mjtTextureRole.mjTEXROLE_RGB)] = grid
    camera = mujoco.MjvCamera()
    camera.distance,camera.azimuth,camera.elevation = .95,90,-13
    return camera


def record(wheel,w,duration,dest,seed=17001):
    """Renderiza a 25 fps con el mismo encuadre de los clips de marcha."""
    from subprocess import Popen, PIPE
    from PIL import Image, ImageDraw, ImageFont
    dest.parent.mkdir(parents=True,exist_ok=True)
    camera = video_camera(wheel.m)
    with mujoco.Renderer(wheel.m,480,720) as renderer, Popen(
            ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x480',
             '-r','25','-i','-','-c:v','libx264','-pix_fmt','yuv420p',str(dest.with_suffix('.mp4'))],stdin=PIPE) as proc:
        def capture(m,d):
            """Renderiza siguiendo al robot, rotula y guarda la captura de referencia (2,02 s)."""
            camera.lookat[:] = [d.qpos[0],d.qpos[1],.16]
            renderer.update_scene(d,camera=camera)
            rgb = Image.fromarray(renderer.render())
            pen = ImageDraw.Draw(rgb)
            pen.rectangle((0,0,720,32),fill='#20272a')
            pen.text((14,8),f'Gekko detallado | Rodadura | {dest.stem} | {d.time:.2f} s | X {d.qpos[0]:+.2f} m',
                     fill='white',font=ImageFont.load_default(size=16))
            proc.stdin.write(rgb.tobytes())
            if abs(d.time-2.02)<.001:
                rgb.save(dest.with_suffix('.png'))
        try:
            wheel.episode(w,seed,duration,capture=capture,detailed=True)
        finally:
            proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Falló la grabación')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--generaciones',type=int,default=50)
    p.add_argument('--poblacion',type=int,default=40)
    p.add_argument('--workers',type=int,default=6)
    p.add_argument('--evaluar',action='store_true')
    p.add_argument('--video',action='store_true')
    p.add_argument('--duracion-prueba',type=float,default=15.)
    p.add_argument('--salida',type=Path,default=ROOT/'evidencia'/'rodadura-rl')
    p.add_argument('--reanudar',type=Path,help='Checkpoint al final de una generación')
    p.add_argument('--reproducir',type=Path,help='Graba una política o checkpoint sin entrenar')
    args=p.parse_args()
    OUT=args.salida
    if args.reproducir:
        weights=np.array(json.loads(args.reproducir.read_text())['weights'])
        record(Wheel(),weights,args.duracion_prueba,OUT/'progreso'/args.reproducir.stem)
        raise SystemExit
    if not args.evaluar:
        train(args)
    evaluate(args.video,args.duracion_prueba)
