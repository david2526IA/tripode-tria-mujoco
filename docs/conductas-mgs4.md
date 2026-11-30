# Conductas de MGS4 como tareas de MuJoCo

Usamos el Gekko detallado de 12 actuadores y entrenamos controladores propios a partir de conductas descritas durante el juego. Los fragmentos enlazados sirven como referencias de escena. Las fuentes permiten identificar el comportamiento general. Los tiempos de apoyo, las trayectorias articulares y los controladores internos del juego siguen sin medirse.

## Referencias y tareas

| Conducta | Evidencia | Prueba propuesta con el Gekko |
|---|---|---|
| Patrullar rodando de ida y vuelta | En el acto 4 se describen Scarabs que ruedan repetidamente y alternan desplazamiento y escaneo. [Guía del acto 4](https://metalgear.fandom.com/wiki/Metal_Gear_Solid_4_Walkthrough/Act_4) · [Metraje del helipuerto, inicio del capítulo](https://www.youtube.com/watch?v=jZZjmvJXPSw&t=31356s) | Entrenar tramo recto primero. Añadir frenada y vuelta hacia la siguiente baliza. Éxito de ida y vuelta medido en varias semillas. |
| Parar y escanear en abanico | Las guías describen haces que se desplazan lateralmente. [Helipuerto](https://www.supercheats.com/guides/metal-gear-solid-4/heliport) | Montar un sensor virtual en el eje de la lente y mantener la esfera estable mientras gira. Medir cobertura angular y desplazamiento involuntario. |
| Desplazarse con los brazos y salvar escalones | Las descripciones del Scarab indican que usa sus tres brazos para caminar. En la base subterránea se describe un Dwarf Gekko subiendo escalones. [Descripción del Scarab](https://metalgear.neoseeker.com/wiki/Scarab) · [Base subterránea](https://www.supercheats.com/guides/metal-gear-solid-4/underground-base) | Pasos alternos con control de la posición de cada mano. Empezar con un escalón de 10 mm. Registrar altura superada, manos en contacto y caídas. |
| Sujetarse a una pared | La guía describe un Dwarf Gekko situado en una pared. [Guía del escenario](https://www.supercheats.com/guides/pdf/metal-gear-solid-4.pdf) | Probar primero un plano inclinado. Para pared vertical incorporar y validar un modelo de agarre y liberación de las manos. Una pose en pared no establece cómo se desplaza por ella. |

El [archivo oficial de Konami](https://img.konami.com/mg/mc2/s/img/top/book_sample_mgs4_en.pdf) identifica al Dwarf Gekko de incógnito en el acto 3. La pose humanoide necesita interacción entre varias unidades, uniones simuladas y equilibrio colectivo. Queda fuera del primer controlador de un solo robot.

Las transiciones levantarse, rodar y recuperar el trípode son tareas de integración de nuestro robot. Se evalúan por separado desde estados dinámicos antes de encadenarlas. Si se quiere imitar con precisión la cadencia, el paso previo es anotar en el metraje qué mano está en contacto y la orientación del cuerpo cuadro a cuadro.

## Primera habilidad implementada. Rodar por un pasillo

El pasillo virtual tiene 40 cm de ancho. El robot parte de canto y gana el ensayo si su centro avanza un metro en 6 s y permanece a menos de 20 cm del eje hasta la meta. La trayectoria se muestrea a 25 Hz. El pasillo mide el rumbo y no aplica fuerzas de pared. La prueba empieza con los pesos de un checkpoint del entrenamiento nocturno y los ajusta por entropía cruzada.

La recompensa de esta fase suma el progreso máximo hacia la meta, limitado a un metro, y 0,5 si supera el ensayo. Resta dos veces la deriva máxima en metros. Entrenamiento, selección y prueba usan semillas distintas. El JSON final compara ambas políticas en las mismas ocho semillas y conserva también el retorno ordinario de rodadura, las vueltas y el impulso de cada mano. Cada checkpoint de pasillo conserva la huella del modelo y de los pesos de origen, la población resumida por sus retornos y el estado del optimizador.

Desde la carpeta del proyecto en VS Code, con el entorno Python de MuJoCo configurado:

```powershell
# Con el entorno virtual activado y requirements.txt instalado.
.\.venv\Scripts\Activate.ps1

# Elige un checkpoint concreto de rodadura para que la comparación sea reproducible.
$checkpoint = 'entrenamientos/rodadura/checkpoints/gen-980.json'

# Ajusta los pesos para mantener el rumbo y graba un ensayo de MuJoCo.
python evaluar_patrulla.py $checkpoint --entrenar 18 --video

# Evalúa cualquier otro checkpoint compatible sin entrenar y guarda en otra carpeta.
python evaluar_patrulla.py $checkpoint --salida salidas/patrulla-base
```

Los resultados se escriben en `salidas/patrulla-mgs4/`. Los checkpoints de la sesión nocturna permanecen en `entrenamientos/rodadura/checkpoints/`.

## Resultado del primer ajuste

Con la generación 980, ambos controladores llegaron a un metro en cinco de ocho ensayos. La política original completó el tramo dentro del pasillo en 2/8 y la ajustada durante 18 generaciones en 3/8. La deriva máxima media por ensayo pasó de 25,9 a 26,9 cm. El ajuste resolvió un caso adicional y todavía deja desviaciones importantes. El vídeo del caso difícil y el registro por semilla se generan en `salidas/patrulla-mgs4/` y no se publican. El siguiente controlador de patrulla necesita observar el error lateral y el rumbo objetivo para corregirlos en cada paso de control.

## Objetivo de la demostración completa

El mismo Gekko empieza de pie, camina hasta una marca, baja la esfera, rueda por un pasillo, frena, se incorpora, escanea un sector y vuelve a la marca. La demostración ocurre en un episodio continuo. Cada transición recibe la posición, velocidades y contactos que deja la habilidad anterior. El circuito se valida en varias semillas con variaciones de fricción y pose inicial. Los umbrales que siguen son objetivos de nuestra simulación.

| Orden | Habilidad | Criterio inicial | Estado |
| --- | --- | --- | --- |
| 1 | Marcha útil | Avanzar 30 cm en 10 s, sin caída, con al menos dos manos apoyadas durante los pasos | La marcha actual conserva tres apoyos y solo avanza unos 7 mm en validación |
| 2 | Rodadura con dirección | Llegar a 1 m en 6 s y evitar que el centro se salga del pasillo de 40 cm en 7/8 semillas reservadas | La prueba inicial dio 3/8 tras el ajuste |
| 3 | Frenada y giro | Frenar a menos de 0,10 m de la marca y orientar el avance de vuelta | Pendiente |
| 4 | Transiciones y recuperación | Pasar de pie a rodadura, recorrer el tramo y recuperar tres apoyos estables durante 2 s | Pendiente, se entrena con estados dejados por el movimiento anterior |
| 5 | Escaneo estacionario | Barrer un sector de 60° con la lente y desplazar la base menos de 2 cm | Pendiente, requiere medir el eje óptico en el simulador |
| 6 | Desniveles y salto corto | Superar primero un escalón de 10 mm, después probar una subida corta con impulso y aterrizaje estable | Pendiente. La guía de la base describe subir escalones con un salto |
| 7 | Inspección en inclinación y pared | Mantener contactos en una rampa y después probar sujeción y liberación en una pared | El agarre vertical requiere una extensión física de las manos |
| 8 | Coordinación de varias unidades | Compartir una ruta, esquivarse y detenerse sin colisión. Explorar acoplamiento entre unidades como ensayo separado | Requiere un escenario con varios modelos. El Dwarf Gekko de incógnito del acto 3 es una referencia para esa fase |

La conexión entre habilidades se puede implementar con un controlador de modos. La orden de alto nivel elige caminar, rodar, frenar, incorporarse o escanear. El controlador comprueba contactos, postura y velocidad antes de cambiar de modo. Para comparar con el juego se anotarán eventos visibles como mano en apoyo, inicio del giro y detención. Cada prueba conserva su checkpoint, semilla, métricas, captura y vídeo.

Se usarán escenas propias de MuJoCo con piso, obstáculos y balizas. Las referencias del acto 4 para patrulla y escaneo, el salto descrito en la base y la escena de incógnito del acto 3 motivan pruebas distintas. [Acto 4 y patrulla](https://metalgear.fandom.com/wiki/Metal_Gear_Solid_4_Walkthrough/Act_4) · [Escalones en la base subterránea](https://www.supercheats.com/guides/metal-gear-solid-4/underground-base) · [Archivo oficial de Konami](https://img.konami.com/mg/mc2/s/img/top/book_sample_mgs4_en.pdf).
