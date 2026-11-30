"""Configuración común de CAD, URDF y MuJoCo. Longitudes en metros."""

import math

# Geometría (m): radio de montaje de los hombros y radio de la carcasa (esfera de 142 mm).
RADIUS = .062
SHELL = .071
# Segmentos entre ejes (brazo y antebrazo) y radio de la esfera de apoyo de la mano.
UPPER = .102
LOWER = .120
FOOT = .022
# Postura de apoyo (rad): giro de hombro, elevación de hombro y flexión de codo.
REST = (0.0, .48, 1.16)
# Altura del centro del chasis con los tres brazos en la postura de apoyo.
HEIGHT = UPPER * math.sin(REST[1]) + LOWER * math.sin(REST[1] + REST[2]) + FOOT
# Tres brazos iguales separados 120 grados.
LEGS = tuple((name, math.radians(degrees)) for name, degrees in (('A', 0), ('B', 120), ('C', 240)))
# Masas (kg) e inercias diagonales (kg·m²) nominales: no están calibradas con hardware.
MASS = {'base': 1.1, 'hub': .105, 'upper': .18, 'lower': .15}
INERTIA = {
    'base': (.0020, .0020, .0020), 'hub': (.000025, .000025, .000025),
    'upper': (.000024, .00022, .00022), 'lower': (.000026, .00026, .00026),
}
# Límites articulares (rad) y par máximo (N·m), en el orden giro, hombro, codo.
RANGES = ((-.95, .95), (-1.75, 1.15), (.15, 2.2))
EFFORT = (3, 6, 6)
COLORS = {'base': '.14 .17 .19 1', 'hub': '.43 .34 .22 1', 'upper': '.19 .23 .25 1', 'lower': '.12 .15 .17 1'}
# Indicadores luminosos: acimut entre los brazos A y B y alturas en mm.
BEACON_ANGLE = math.pi/3
BEACON_HEIGHTS = (-8, 0, 8)


def mount(angle):
    """Posición del hombro respecto al centro del chasis para un brazo en el acimut `angle` (rad)."""
    return RADIUS * math.cos(angle), RADIUS * math.sin(angle), 0
