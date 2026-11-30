"""Prueba rota a propósito (tarea 6.9): el PR que la trae tiene que quedar en rojo. No se mergea."""
import unittest


class TestRota(unittest.TestCase):
    def test_rota(self):
        self.assertEqual(1, 2)
