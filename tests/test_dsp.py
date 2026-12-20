"""Deterministic synthetic recordings with injected, known sample positions."""

import json
import unittest

import numpy as np

from speechtrace.dsp import analyze


class AudioComparisonTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(337)
        self.x = self.rng.normal(0, .09, 16000 * 5).astype(np.float32)

    def test_offset_with_gain_polarity_noise_and_natural_silence(self):
        self.x[16000:32000] = 0
        y = self.x * -.43 + self.rng.normal(0, .002, len(self.x))
        result = analyze(self.x, np.pad(y, (23497, 0)))
        self.assertAlmostEqual(result["offset_ms"], 23497 / 16, delta=.1)
        self.assertGreater(result["confidence"], .95)
        self.assertFalse(result["events"])
        json.dumps(result, allow_nan=False)

    def test_replaced_with_silence_and_clipping(self):
        y = self.x.copy()
        y[16000:21120] = 0
        y[48000:54400] = np.clip(y[48000:54400] * 16, -1, 1)
        result = analyze(self.x, np.pad(y, (2048, 0)))
        self.assertEqual(result["offset_ms"], 128)
        self.assertEqual(self.intervals(result),
                         [("dropout", 1000, 1320), ("clipping", 3000, 3400)])
        json.dumps(result, allow_nan=False)

    def test_deleted_and_inserted_not_silent_replacement(self):
        x = self.x
        y = np.r_[np.zeros(2048), x[:16000], x[24000:48000], np.zeros(3200), x[48000:]]
        result = analyze(x, y)
        self.assertEqual(result["offset_ms"], 128)
        self.assertEqual(self.intervals(result),
                         [("missing", 1000, 1500), ("inserted", 3000, 3000)])
        self.assertEqual(result["drift_ppm"], 0)
        self.assertEqual(result["jitter_ms"], 0)

    def test_head_and_tail_cropped_at_8khz(self):
        result = analyze(self.x, self.x[2400:-1600], 8000)
        self.assertEqual(result["offset_ms"], -300)
        self.assertEqual(self.intervals(result),
                         [("missing", 0, 300), ("missing", 9800, 10000)])

    def test_quiet_tail_after_a_cut_is_not_misreported_as_truncated(self):
        self.x[64000:] *= .05
        y = np.r_[self.x[:55000], self.x[64000:]]
        result = analyze(self.x, y)
        self.assertEqual(self.intervals(result), [("missing", 3437.5, 4000)])

    def test_silence_trim_has_no_unique_cut_location(self):
        self.x[16000:32000] = 0
        result = analyze(self.x, np.r_[self.x[:20000], self.x[24000:]])
        event, = result["events"]
        self.assertEqual(event["kind"], "missing")
        self.assertEqual(event["severity"], "warning")
        self.assertEqual(event["end_ms"] - event["start_ms"], 250)

    def test_clock_drift_not_a_cut(self):
        # Low-pass the test noise so that interpolation preserves its waveform.
        x = np.convolve(self.x, np.hanning(17) / 8., mode="same")
        t = np.arange(len(x))
        y = np.interp(t * .9998, t, x)
        result = analyze(x, y)
        self.assertAlmostEqual(result["drift_ppm"], 200, delta=8)
        self.assertLess(result["jitter_ms"], .1)
        self.assertFalse(result["events"])

    def test_unmatched_burst_with_same_level_and_duration(self):
        y = self.x.copy()
        y[16000:32000] = y[48000:64000]
        result = analyze(self.x, y)
        event, = result["events"]
        self.assertEqual(event["kind"], "mismatch")
        self.assertAlmostEqual(event["start_ms"], 1000, delta=200)
        self.assertAlmostEqual(event["end_ms"], 2000, delta=200)

    def test_silence_unrelated_and_periodic_inputs_are_inconclusive(self):
        tone = .2 * np.sin(2 * np.pi * 440 * np.arange(32000) / 16000)
        loop = np.tile(self.x[:8000], 5)
        cases = [(self.x, np.zeros_like(self.x)), (self.x[::-1], self.x),
                 (tone, np.roll(tone, 64)), (loop, np.pad(loop, (800, 0))),
                 (self.x[:100], self.x[:100])]
        for i, (x, y) in enumerate(cases):
            with self.subTest(case=i):
                result = analyze(x, y)
                self.assertIsNone(result["offset_ms"])
                self.assertEqual(result["confidence"], 0)
                self.assertEqual(len(result["events"]), 1)
                self.assertIn(result["events"][0]["kind"], ("low_confidence", "mismatch"))

    def test_invalid_input(self):
        for invalid in (np.empty(0), np.array([np.nan]), np.zeros((2, 8))):
            with self.assertRaises(ValueError):
                analyze(invalid, self.x)
        with self.assertRaises(ValueError):
            analyze(self.x, self.x, 0)

    @staticmethod
    def intervals(result):
        return [(e["kind"], e["start_ms"], e["end_ms"]) for e in result["events"]]


if __name__ == "__main__":
    unittest.main()
