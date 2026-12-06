import unittest
from unittest.mock import patch

from pydantic import ValidationError

import main


class FakeCursor:
    lastrowid = 42

    def __init__(self):
        self.query = None
        self.values = None
        self.closed = False

    def execute(self, query, values):
        self.query = query
        self.values = values

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self):
        self.cursor_instance = FakeCursor()
        self.committed = False
        self.closed = False

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed = True

    def rollback(self):
        raise AssertionError("Unexpected rollback")

    def close(self):
        self.closed = True


class SimulationSnapshotTests(unittest.TestCase):
    @patch("main.mysql_connection")
    def test_snapshot_is_inserted_and_committed(self, mysql_connection):
        connection = FakeConnection()
        mysql_connection.return_value = connection
        snapshot = main.SimulationSnapshotRequest(
            hour=12,
            wind_speed_mps=12,
            turbine_kw=30,
            pump_kw=8,
            wind_share_percent=75,
            grid_kw=2,
            tank_level_percent=64.5,
        )

        result = main.save_simulation_snapshot(snapshot)

        self.assertEqual(result, {"saved": True, "id": 42})
        self.assertIn("INSERT INTO simulation_snapshots", connection.cursor_instance.query)
        self.assertEqual(connection.cursor_instance.values, snapshot.model_dump())
        self.assertTrue(connection.committed)
        self.assertTrue(connection.cursor_instance.closed)
        self.assertTrue(connection.closed)

    def test_snapshot_rejects_invalid_hours_and_percentages(self):
        with self.assertRaises(ValidationError):
            main.SimulationSnapshotRequest(
                hour=24,
                wind_speed_mps=5,
                turbine_kw=1,
                pump_kw=1,
                wind_share_percent=50,
                grid_kw=0.5,
                tank_level_percent=50,
            )

        with self.assertRaises(ValidationError):
            main.SimulationSnapshotRequest(
                hour=12,
                wind_speed_mps=5,
                turbine_kw=1,
                pump_kw=1,
                wind_share_percent=101,
                grid_kw=0.5,
                tank_level_percent=50,
            )


if __name__ == "__main__":
    unittest.main()
