import unittest
from unittest.mock import patch

from fastapi import HTTPException

import main


class LeakSimulationTests(unittest.TestCase):
    def test_leak_sizes_return_hourly_series_and_identify_the_injected_node(self):
        previous_volume = 0.0
        for area in (1e-6, 1e-5, 5e-5):
            with self.subTest(area=area):
                result = main.run_leak_simulation(area, "J3")
                self.assertEqual(len(result["hours"]), 24)
                self.assertEqual(len(result["normal_pressure"]), 24)
                self.assertEqual(len(result["leaking_pressure"]), 24)
                self.assertEqual(result["leak_node"], "J3")
                self.assertEqual(result["suspect"]["id"], "J3")
                self.assertGreater(result["m3_day"], previous_volume)
                self.assertAlmostEqual(result["kwh_day"], result["m3_day"] * main.PUMP_KWH_PER_M3)
                previous_volume = result["m3_day"]

    def test_unknown_leak_junction_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            main.run_leak_simulation(1e-5, "J99")
        self.assertEqual(raised.exception.status_code, 422)

    def test_each_configured_junction_can_be_simulated(self):
        for node_id in main.LEAK_JUNCTIONS:
            with self.subTest(node_id=node_id):
                result = main.run_leak_simulation(1e-5, node_id)
                self.assertEqual(result["leak_node"], node_id)
                self.assertIn(result["suspect"]["id"], main.LEAK_JUNCTIONS)
                self.assertGreater(result["m3_day"], 0)

    @patch("main.mysql_connection", side_effect=HTTPException(status_code=503, detail="database unavailable"))
    def test_visual_result_is_returned_with_explicit_persistence_failure(self, _mysql_connection):
        result = main.leak_visual(1e-5, "J3")
        self.assertEqual(result["suspect"]["id"], "J3")
        self.assertEqual(result["persistence"], {"saved": False, "error": "database unavailable"})

    @patch("main.mysql_connection", side_effect=HTTPException(status_code=503, detail="database unavailable"))
    def test_alert_read_returns_explicit_unavailable_status(self, _mysql_connection):
        self.assertEqual(
            main.leak_alerts(),
            {"alerts": [], "available": False, "error": "database unavailable"},
        )


if __name__ == "__main__":
    unittest.main()
