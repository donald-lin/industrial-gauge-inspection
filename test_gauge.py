import unittest

from gauge import Dial, consensus, read


class NeedleTest(unittest.TestCase):
    def setUp(self):
        self.dial = Dial(210, 250, 50, 300)

    def sample(self, ring=(0.04, 0.15), **changes):
        quality = {"width": 350, "sharpness": 60, "prominence": 0.08}
        return read(self.dial, 100, ring, **(quality | changes))

    def test_counterweight_reversal(self):
        self.assertEqual(self.sample(), 120)
        self.assertEqual(self.sample((0.15, 0.04)), 300)

    def test_ambiguous_tip(self):
        self.assertIsNone(self.sample((0.10, 0.12)))
        self.assertIsNone(self.sample((0, 0.049)))

    def test_gates(self):
        for key, value in [("width", 349), ("sharpness", 59), ("prominence", 0.079)]:
            with self.subTest(key=key):
                self.assertIsNone(self.sample(**{key: value}))

    def test_wrap(self):
        self.assertEqual(self.dial.convert(0), 200)
        self.assertEqual(self.dial.convert(360), 200)
        self.assertEqual(self.dial.convert(210), 50)

    def test_reversed_scale(self):
        self.assertEqual(Dial(30, 90, 0, 60, clockwise=False).convert(330), 40)

    def test_dead_arc(self):
        self.assertIsNone(self.dial.convert(180))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            Dial(0, 0, 0, 250)
        self.assertIsNone(self.sample((float("nan"), 0.1)))


class VotingTest(unittest.TestCase):
    def test_warmup(self):
        self.assertIsNone(consensus([118, 119, 120], 250))

    def test_three_consecutive_outliers(self):
        self.assertEqual(consensus([119, 121, 120, 120, 278, 281, 279], 250), 120)

    def test_window_expires(self):
        self.assertIsNone(consensus([120, 120, 120, 120, 200, 220, 240, 260], 250))

    def test_missing_values(self):
        self.assertEqual(
            consensus([119, 121, None, 120, False, float("inf"), 120], 250), 120
        )

    def test_different_tolerances(self):
        values = [120, 120, 130, 130]
        self.assertIsNone(consensus(values, 250))
        self.assertEqual(consensus(values, 250, small=True), 125)

    def test_tie_favors_newest_center(self):
        # 3 and 6 each have five neighbors including themselves.
        values = [0, 0, 3, 4, 6, 9, 9]
        self.assertEqual(consensus(values, 100), 6)
        self.assertEqual(consensus(values[::-1], 100), 3)
