"""Pruebas de importación, apoyos y rodadura por gravedad de Tria."""

import unittest

import mujoco

from demo import ALTERNATING_PHASES, ROOT, report, setup
from roll import run as roll


class TriaTest(unittest.TestCase):
    """Comprobaciones físicas del modelo publicado."""
    def test_both_formats_import(self):
        """MJCF y URDF cargan con las articulaciones, mallas y sensores esperados."""
        model, data = setup()
        urdf = mujoco.MjModel.from_xml_path(str(ROOT/'tria.urdf'))
        self.assertEqual(urdf.njnt, 9)
        self.assertEqual(model.njnt, 10)
        self.assertEqual(model.nmesh, urdf.nmesh)
        self.assertEqual(model.nu, 9)
        self.assertEqual(model.nsensor, 3)
        self.assertTrue(all(data.sensordata > 5))

    def test_continuous_support_moves_each_arm(self):
        """Los tres apoyos se mantienen y cada extremo se recoloca."""
        result, rows = report(*setup())
        self.assertEqual(result['apoyos_minimos'], 3)
        self.assertGreater(result['fuerza_minima_n'], 4)
        self.assertGreater(min(result['distancia_apoyo_m'].values()), .02)
        self.assertGreater(result['desplazamiento_xyz_m'][0], .01)

    def test_alternating_support_lifts_every_arm(self):
        """Cada brazo se eleva con los otros dos soportando el peso."""
        result, rows = report(*setup(), phases=ALTERNATING_PHASES)
        self.assertEqual(result['apoyos_minimos'], 2)
        self.assertGreater(min(result['apoyo_doble_s'].values()), .15)
        self.assertGreater(min(result['elevacion_maxima_m'].values()), .008)
        self.assertGreater(min(result['fuerzas_finales_n']), 5)

    def test_folded_robot_rotates_down_the_ramp(self):
        """Plegado, rueda por la rampa dando más de tres vueltas."""
        result = roll()
        self.assertGreater(result['avance_x_m'], 2)
        self.assertGreater(result['giro_y_grados'], 1080)
        self.assertGreater(result['tiempo_contacto_carcasa_s'], .2)
