"""Exporta los retornos auditables, dibuja la curva y graba hitos comparables."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from entrenar_rodadura import ROOT, Wheel, record


def read(path):
    """Lee un JSON en UTF-8."""
    return json.loads(path.read_text(encoding='utf-8'))


def curve(history, output):
    """Ejes lineales comunes: cada serie conserva su propio horizonte temporal."""
    width, height = 1000, 480
    image = Image.new('RGB', (width,height), '#f6f5f0')
    pen = ImageDraw.Draw(image)
    def label_font(size):
        """Primera fuente TrueType disponible; la de Pillow como último recurso."""
        for family in ('arial.ttf','DejaVuSans.ttf'):
            try:
                return ImageFont.truetype(family,size)
            except OSError:
                continue
        return ImageFont.load_default(size=size)
    font = label_font(16)
    left, right, top, bottom = 75, 950, 95, 404
    series = [('train_mean','Población · 3,6 s','#777b87'), ('train','Mejor · 3,6 s','#236ca4'),
              ('validation','Validación · 6 s','#a63f30')]
    values = [r[key] for key,_,_ in series for r in history]
    low, high = np.floor(min(values)*2)/2, np.ceil(max(values)*2)/2
    high = max(high,low+.5)

    def xy(i, value):
        """Pasa (índice de generación, valor) a píxeles de la gráfica."""
        return (left+i*(right-left)/max(1,len(history)-1), bottom-(value-low)*(bottom-top)/(high-low))

    pen.text((left,13),'Rodadura en plano | Retorno por generación',fill='#171920',font=label_font(27))
    for y in np.linspace(low,high,5):
        _, py = xy(0,y)
        pen.line((left,py,right,py),fill='#d4d5d4')
        pen.text((10,py-9),f'{y:.2f}',fill='#333333',font=font)
    for i in sorted({0,*range(9,len(history),10),len(history)-1}):
        px,_ = xy(i,0)
        pen.text((px-5,bottom+8),str(history[i]['generation']),fill='#333333',font=font)
    pen.text((450,445),'Generación',fill='#333333',font=font)
    for i,(key,label,color) in enumerate(series):
        pen.text((left+280*i,53),label,fill=color,font=font)
        points = [xy(j,r[key]) for j,r in enumerate(history)]
        if len(points)>1:
            pen.line(points,fill=color,width=3)
    image.save(output)


def export(out):
    """Desglosa las seis contribuciones y comprueba su suma contra el retorno guardado."""
    states = sorted((out/'checkpoints').glob('gen-*.json'),key=lambda path:int(path.stem.split('-')[-1]))
    if not states:
        raise FileNotFoundError('Faltan checkpoints')
    with (out/'episodios.csv').open('w',newline='',encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow('generacion fase candidato semilla x_m y_m vueltas impulso_A_Ns impulso_B_Ns impulso_C_Ns carcasa_s avance_giro avance giro deriva tres_manos carcasa retorno'.split())
        for path in states:
            state = read(path)
            for phase in ('train','validation'):
                for candidate,trials in enumerate(state[phase+'_runs']):
                    for seed,r in zip(state[phase+'_seeds'],trials,strict=True):
                        angle = r['vueltas']*2*np.pi
                        x,y,imp,t = (r[k] for k in ('x_m','y_m','impulso_positivo_x_Ns','contacto_carcasa_s'))
                        terms = [min(x,.17*angle),.22*x,.035*angle,-.42*abs(y),.07*min(min(imp),2),.15*min(t,1)]
                        if not np.isclose(sum(terms),r['reward']):
                            raise ValueError(f'Retorno inconsistente en {path}')
                        writer.writerow([state['generation'],phase,candidate,seed,x,y,r['vueltas'],*imp,t,*terms,r['reward']])
    # Cada archivo identifica su propia generación incluso con historial compacto.
    history = [read(path)['history'][-1] for path in states]
    with (out/'generaciones.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=list(history[0]))
        writer.writeheader()
        writer.writerows(history)
    curve(history,out/'recompensas.png')
    rows=read(out/'evaluacion.json')
    with (out/'pruebas.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.writer(file)
        keys=[k for k in rows['aprendida'][0] if k!='impulso_positivo_x_Ns']
        writer.writerow(['control',*keys,'impulso_A_Ns','impulso_B_Ns','impulso_C_Ns'])
        for control,trials in rows.items():
            for r in trials:
                writer.writerow([control,*[r[k] for k in keys],*r['impulso_positivo_x_Ns']])


def milestones(out):
    """Mantiene constante la semilla para comparar la evolución visual de la política."""
    wheel = Wheel()
    config = read(out/'configuracion.json')
    dest = out/'progreso'
    for generation in sorted({1,config['generations']//2 or 1,config['generations']}):
        path=out/'checkpoints'/f'gen-{generation:03}.json'
        weights=np.array(read(path)['weights'])
        record(wheel,weights,6.,dest/path.stem)
    # La muestra mediana inferior por avance evita seleccionar el mejor ensayo.
    trials=sorted(read(out/'evaluacion.json')['aprendida'],key=lambda r:r['x_m'])
    seed=trials[(len(trials)-1)//2]['seed']
    record(wheel,np.array(read(out/'politica.json')['weights']),config['test_s'],dest/f'mediana-{seed}',seed)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--salida',type=Path,default=ROOT/'evidencia'/'rodadura-rl')
    parser.add_argument('--videos',action='store_true',help='Renderiza además tres hitos y el ensayo mediano')
    args=parser.parse_args()
    export(args.salida)
    if args.videos:
        milestones(args.salida)
