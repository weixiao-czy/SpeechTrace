import unittest

from speechtrace.regression import compare


def sample(name):
    return {
        "id": name, "reference_key": "b" * 64, "source": "files", "lead_in_ms": 0,
        "alignment": {"offset_ms": 120, "confidence": .92, "jitter_ms": 1},
        "events": [],
        "transcript": {"reference": "测试", "capture": "测试", "missing": 0},
    }


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.before, self.after = sample("baseline"), sample("candidate")

    def metrics(self):
        result = compare(self.before, self.after)
        return {m["key"]: m for m in result["metrics"]}

    def test_deduplicate_intervals_and_compare(self):
        self.before["events"] = [
            {"kind": "dropout", "start_ms": 150, "end_ms": 300},
            {"kind": "missing", "start_ms": 100, "end_ms": 180},
            {"kind": "clipping", "start_ms": 400, "end_ms": 500},
        ]
        self.before["transcript"].update(capture="测", missing=1)
        self.after["alignment"].update(offset_ms=80, confidence=.99, jitter_ms=1.2)
        self.assertEqual({k: v["delta"] for k, v in self.metrics().items()}, {
            "events": -3, "gap_ms": -200, "offset_ms": -40,
            "confidence": 7, "jitter_ms": .2, "missing_words": -1,
        })

    def test_reject_incompatible_inputs(self):
        for changed in [{"id": "baseline"}, {"reference_key": "other"}, {"reference_key": ""}]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                compare(self.before, dict(self.after, **changed))

    def test_unmatched_or_incomplete(self):
        self.after["events"] = [{"kind": "mismatch"}]
        self.after["alignment"].update(offset_ms=None, confidence=0)
        self.after["transcript"] = None
        metrics = self.metrics()
        for field in ["events", "gap_ms", "offset_ms", "jitter_ms", "missing_words"]:
            self.assertIsNone(metrics[field]["delta"])
        self.assertTrue(compare(self.before, self.after)["notes"])

    def test_different_origins_and_transcripts(self):
        self.after.update(source="loopback", lead_in_ms=200)
        self.after["transcript"]["reference"] = "另一段参考"
        self.assertIsNone(self.metrics()["offset_ms"]["delta"])
        self.assertIsNone(self.metrics()["missing_words"]["delta"])
        self.before.update(source="loopback", lead_in_ms=200)
        self.assertEqual(self.metrics()["offset_ms"]["delta"], 0)
