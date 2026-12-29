import sqlite3
import unittest

from monitor import Frame, Monitor, replay


class TelemetryTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.m = Monitor(self.db)

    def test_replay(self):
        replay(self.m)
        self.assertEqual(
            self.m.incidents(),
            [
                ("low_fps", 0, 10, 12, "recovered"),
                ("fall", 12, 12, 16, "lost_signal"),
                ("offline", 16, 20, 24, "recovered"),
            ],
        )

    def test_no_false_outage_before_first_contact(self):
        for t in range(5):
            self.m.poll(t, None)
        self.assertEqual(self.m.incidents(), [])

    def test_two_misses(self):
        self.m.poll(0, Frame(40))
        self.m.poll(2, None)
        self.m.poll(4, None)
        self.m.poll(6, Frame(40))
        self.assertFalse(self.m.incidents())

    def test_no_stale_fps(self):
        self.m.poll(0, Frame(40))
        self.m.poll(2, None)
        self.assertIn("robot_up 0", self.m.metrics())
        self.assertNotIn("robot_fps", self.m.metrics())

    def test_slow_burst(self):
        for t in range(10):
            self.m.poll(t, Frame(20))
        self.m.poll(10, Frame(30))
        self.assertFalse(self.m.incidents())

    def test_gap_breaks_low_fps_evidence(self):
        for t in range(12):
            self.m.poll(t, None if t == 5 else Frame(18))
        self.assertFalse(self.m.incidents())

    def test_long_alarm_is_one_incident(self):
        for t in range(10):
            self.m.poll(t, Frame(40, True))
        self.m.poll(10, Frame(40))
        self.assertEqual(self.m.incidents(), [("fall", 0, 0, 10, "recovered")])
        self.assertIn('robot_incidents_total{kind="fall"} 1', self.m.metrics())

    def test_restart_preserves_uncertainty(self):
        self.m.poll(0, Frame(40, True))
        self.assertEqual(
            Monitor(self.db).incidents(), [("fall", 0, 0, None, "restart")]
        )

    def test_bad_samples(self):
        with self.assertRaises(ValueError):
            self.m.poll(1, Frame(float("nan")))
        self.m.poll(1, Frame(30))
        with self.assertRaises(ValueError):
            self.m.poll(1, None)

    def test_deadband_and_drift(self):
        self.assertEqual(self.m.gauge("A", 100, "NORMAL"), "saved")
        self.assertEqual(self.m.gauge("A", 101, "NORMAL"), "within band")
        self.assertEqual(self.m.gauge("A", 101.1, "NORMAL"), "saved")

    def test_state_change_and_separate_instruments(self):
        for gauge, state in [("A", "NORMAL"), ("A", "WARNING"), ("B", "NORMAL")]:
            self.assertEqual(self.m.gauge(gauge, 100, state), "saved")

    def test_invalid_readings(self):
        for value in [False, None, float("nan"), float("inf")]:
            self.assertEqual(self.m.gauge("A", value, "NORMAL"), "invalid")
        self.assertEqual(self.m.gauge("A", 0, "TOO_FAR"), "invalid")
