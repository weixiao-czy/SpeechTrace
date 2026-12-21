"""Regression cases based on WASAPI experiments. No device opens by default."""
import argparse
from pathlib import Path
import unittest

import numpy as np
import soxr

from speechtrace import audio, devices, dsp


def speech():
    path = Path(__file__).resolve().parents[1] / "examples" / "reference.wav"
    samples = audio.read_track(path).data
    return samples * (.045 / np.max(np.abs(samples)))


def faults(x):
    """Modify playback only. Times are expressed on the untouched 16 kHz reference."""
    y = x.copy()
    y[48000:64000] = 0
    y[112000:120000] = x[16000:24000]
    y[156800:164000] = np.clip(8 * x[156800:164000], -.02, .02)
    return np.r_[y[:24000], y[25920:88000], np.zeros(1280, np.float32), y[88000:]]


EXPECTED = [
    ("missing", 1500, 1620), ("dropout", 3000, 4000),
    ("inserted", 5500, 5500), ("mismatch", 7000, 7500),
    ("clipping", 9800, 10250),
]


def intervals(result):
    return [(e["kind"], e["start_ms"], e["end_ms"]) for e in result["events"]]


class LoopbackTests(unittest.TestCase):
    def test_fractional_lag_and_five_faults(self):
        x = speech()
        y = faults(x)
        t = np.arange(len(y))
        # Fractional delay near a pause used to move the cut by 180 ms.
        shifted = np.interp(t - .4, t, y)
        result = dsp.analyze(x, np.pad(shifted, (3254, 6400)))
        actual = intervals(result)
        self.assertEqual(len(actual), len(EXPECTED), actual)
        for (kind, a, b), (want, start, end) in zip(actual, EXPECTED):
            self.assertEqual(kind, want)
            self.assertAlmostEqual(a, start, delta=10)
            self.assertAlmostEqual(b, end, delta=10)
        self.assertIn("平顶", result["events"][-1]["detail"])

    def test_buffer_loss_repeat_and_silence(self):
        x = speech()
        i = 4500 * 16
        for ms in (10, 20, 300):
            n = ms * 16
            with self.subTest(ms=ms):
                cut = dsp.analyze(x, np.r_[x[:i], x[i+n:]])
                self.assertEqual(intervals(cut), [("missing", 4500, 4500 + ms)])
                self.assertAlmostEqual(cut["drift_ppm"], 0, delta=2)
                repeat = dsp.analyze(x, np.r_[x[:i], x[i-n:]])
                self.assertEqual(intervals(repeat), [("inserted", 4500, 4500)])
                self.assertAlmostEqual(repeat["drift_ppm"], 0, delta=2)
        mute = x.copy()
        mute[i+48:i+208] = 0  # cross a 10 ms frame boundary
        self.assertEqual(intervals(dsp.analyze(x, mute)), [("dropout", 4503, 4513)])

    def test_short_replacement(self):
        x = speech()
        y = x.copy()
        y[72000:72960] = x[16000:16960]
        self.assertEqual(intervals(dsp.analyze(x, y)), [("mismatch", 4500, 4560)])

    def test_gain_polarity_and_existing_flat_peaks(self):
        x = speech()
        for original in (x, faults(x)):
            self.assertEqual(intervals(dsp.analyze(original, -.2 * original)), [])

    def test_resampling_with_clock_drift(self):
        x = speech()
        for ppm in (-250, 500):
            y = soxr.resample(x, 1000000, 1000000 + ppm)
            result = dsp.analyze(x, y)
            self.assertAlmostEqual(result["drift_ppm"], ppm, delta=5)
            self.assertEqual(intervals(result), [])


def live():
    parser = argparse.ArgumentParser(description="List outputs or play two speech probes. "
                                     "The entire output mix is analyzed in memory.")
    parser.add_argument("--device", help="Exact output name")
    parser.add_argument("--confirm", action="store_true", help="Allow playback and loopback")
    args = parser.parse_args()
    outputs = devices.outputs()
    if not args.device and not args.confirm:
        for item in outputs:
            print(item["name"])
        return
    matches = [item for item in outputs if item["name"] == args.device]
    if len(matches) != 1 or not args.confirm:
        parser.error("Choose one unambiguous --device and pass --confirm.")
    x = speech()
    for label, probe, expected in [("clean", x, []), ("injected", faults(x), EXPECTED)]:
        recorded, rate = devices.loopback(probe, audio.RATE, matches[0]["id"])
        result = dsp.analyze(x, recorded, rate)
        actual = intervals(result)
        print(label, "offset_ms", result["offset_ms"], "confidence", result["confidence"],
              "drift_ppm", result["drift_ppm"], "events", actual, flush=True)
        if len(actual) != len(expected) or any(
            kind != want or abs(a - start) > 20 or abs(b - end) > 20
            for (kind, a, b), (want, start, end) in zip(actual, expected)
        ):
            raise SystemExit(f"Unexpected {label} result. Expected {expected} (±20 ms).")


if __name__ == "__main__":
    live()
