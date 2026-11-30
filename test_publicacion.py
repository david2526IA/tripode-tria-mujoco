"""Vigila que no se publiquen rutas de un equipo ni material derivado de terceros.

Las reglas salen de ``ATRIBUCIONES.md``: las mallas de MakerWorld y las grabaciones
hechas con ellas se quedan en local.
"""

import fnmatch
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROHIBIDOS = (
    'HANDOFF.md',
    'cad/tria.blend',  # guarda rutas del equipo donde se creó
    '*.zip',
    'salidas/*',
    'entrenamientos/*',
    'evidencia/rodadura-rl/*.mp4',
    'evidencia/rodadura-rl/rodadura.png',
    'evidencia/rodadura-rl/progreso/*',
)
STL_PROPIOS = {f'stl/{nombre}.stl' for nombre in ('base', 'hub', 'upper', 'lower')}
# Ruta absoluta a la carpeta personal en Windows, macOS o Linux.
RUTA_PERSONAL = re.compile(rb'[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2}\w|/(?:home|Users)/(?!usuario\b)\w+/')


def versionados():
    """Ficheros que git publica."""
    salida = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    return [nombre for nombre in salida.decode('utf-8').split('\0') if nombre]


class PublicacionTest(unittest.TestCase):
    """Reglas sobre el contenido versionado."""

    def test_sin_material_excluido(self):
        """Ni traspasos locales, ni escenas con rutas, ni grabaciones con mallas ajenas."""
        encontrados = [n for n in versionados() if any(fnmatch.fnmatch(n, p) for p in PROHIBIDOS)]
        self.assertEqual(encontrados, [])

    def test_solo_las_mallas_propias(self):
        """Los únicos STL son las cuatro piezas de Tria."""
        mallas = {n for n in versionados() if n.lower().endswith('.stl')}
        self.assertEqual(mallas, STL_PROPIOS)

    def test_sin_rutas_personales(self):
        """Ningún fichero contiene la ruta de la carpeta personal de un equipo."""
        con_ruta = [n for n in versionados() if RUTA_PERSONAL.search((ROOT/n).read_bytes())]
        self.assertEqual(con_ruta, [])


if __name__ == '__main__':
    unittest.main()
