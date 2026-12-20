"""Exercise audio decoding and the shared report store using synthetic inputs."""

import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf

from speechtrace import audio, service


def chirp(rate):
    # Same continuous signal sampled independently at each test rate.
    t = np.arange(rate * 2) / rate
    return (.4 * np.sin(2 * np.pi * t * (220 + 520 * t))
            + .2 * np.sin(2 * np.pi * t * (2600 - 480 * t))).astype(np.float32)


def encoded(samples, rate=16000, fmt="WAV", subtype=None):
    data = BytesIO()
    sf.write(data, samples, rate, format=fmt, subtype=subtype)
    return data


class AudioTests(unittest.TestCase):
    def test_cross_rate_stereo_codecs_preserve_delay(self):
        reference = audio.Track("基准.wav", chirp(16000))
        for fmt, hz in (("WAV", 8000), ("FLAC", 44100), ("OGG", 48000), ("MP3", 44100)):
            with self.subTest(format=fmt):
                if fmt == "MP3" and not sf.check_format(fmt, "MPEG_LAYER_III"):
                    self.skipTest("libsndfile has no MP3 encoder")
                y = np.pad(chirp(hz), (round(.12 * hz), 0))
                source = encoded(np.column_stack([y, y / 2]), hz, fmt)
                track = audio.decode(r"C:\input/采集." + fmt, source)
                self.assertEqual(track.name, "采集." + fmt)
                self.assertEqual(track.data.ndim, 1)
                self.assertEqual(track.data.dtype, np.float32)
                report = service.produce([reference, track])
                self.assertEqual(report["analysis_rate"], 16000)
                self.assertEqual(report["capture"]["sample_rate"], hz)
                self.assertEqual(report["capture"]["channels"], 2)
                self.assertAlmostEqual(report["capture"]["duration_ms"], 2120, delta=1)
                self.assertAlmostEqual(report["alignment"]["offset_ms"], 120, delta=1)
                self.assertGreater(report["alignment"]["confidence"], .9)
                self.assertFalse(report["events"])

    def test_downmix_uses_all_channels(self):
        x = chirp(16000)
        channels = np.column_stack([x, x, -x, np.zeros_like(x)])
        track = audio.decode("多声道.wav", encoded(channels, subtype="FLOAT"))
        self.assertEqual(track.channels, 4)
        np.testing.assert_allclose(track.data, x / 4, atol=1e-7)

    def test_invalid_audio_is_rejected(self):
        cases = [
            ("扩展名.txt", encoded(chirp(16000))),
            ("损坏.wav", BytesIO(b"RIFF\x00\x00\x00\x00WAVE")),
            ("空白.wav", encoded(np.zeros(0))),
            ("过短.wav", encoded(np.zeros(1599))),
            ("非有限.wav", encoded(np.full(1600, np.nan), subtype="FLOAT")),
            ("过多声道.wav", encoded(np.zeros((1600, 9)))),
            ("采样率越界.wav", encoded(np.zeros(1600), 3000)),
            ("超时.wav", encoded(np.zeros(4000 * 300 + 1, dtype="int16"), 4000)),
        ]
        for name, source in cases:
            with self.subTest(name=name), self.assertRaises(ValueError):
                audio.decode(name, source)
        with patch.object(audio, "LIMIT", 1024), self.assertRaises(ValueError):
            audio.decode("过大.wav", encoded(chirp(16000)))


class TranscriptTests(unittest.TestCase):
    def test_chinese_changes_preserve_original_character_spans(self):
        a = "请检查 AI 采集对齐测试，第二遍。"
        b = "请检查 ai 采集测试，第3遍，现在。"
        result = service.compare_transcripts(a, b)
        self.assertEqual((result["missing"], result["added"], result["replaced"]), (2, 2, 1))
        changes = result["changes"]
        self.assertEqual([(c["kind"], c["reference"], c["capture"]) for c in changes],
                         [("delete", "对齐", ""), ("replace", "二", "3"), ("insert", "", "现在")])
        for change in changes:
            for key, text in (("reference", a), ("capture", b)):
                span = change[key + "_span"]
                self.assertEqual(text[slice(*span)] if span else "", change[key])

    def test_punctuation_case_empty_and_text_limits(self):
        self.assertFalse(service.compare_transcripts("测试，Hello!", "测试 hello")["changes"])
        self.assertEqual(service.compare_transcripts("语音 test", "")["missing"], 3)
        for text in ["过" * 5001, "." * 20001]:
            with self.assertRaises(ValueError):
                service.compare_transcripts(text, "")


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"SPEECHTRACE_HOME": str(self.root / "报告")}))
        x = chirp(16000)
        self.tracks = [audio.Track("参考.wav", x), audio.Track("重采样.wav", x * .8),
                       audio.Track("采集.wav", np.pad(x, (1600, 0)))]

    def test_run_files_persists_report_and_envelopes_only(self):
        paths = [self.root / t.name for t in self.tracks]
        for p, track in zip(paths, self.tracks):
            p.write_bytes(track.wav())
        report = service.run_files(paths[0], paths[2], "测试对齐", "测试",
                                   intermediate_paths=[paths[1]], label=" 对照实验 ")
        self.assertFalse(report["audio_saved"])
        self.assertEqual(report["transcript"]["missing"], 2)
        self.assertEqual(report["intermediate"][0]["track"]["name"], "重采样.wav")
        self.assertEqual(service.get_report(report["id"]), report)
        folder = service.directory(report["id"])
        self.assertEqual({p.name for p in folder.iterdir()}, {"report.json", "waves.json"})
        waves = json.loads((folder / "waves.json").read_text(encoding="utf8"))
        self.assertEqual(waves, [audio.read_track(p).envelope() for p in paths])
        entry, = service.list_reports()
        self.assertEqual((entry["id"], entry["label"], entry["offset_ms"]),
                         (report["id"], "对照实验", 100))

    def test_opt_in_audio_round_trips_all_stages(self):
        report = service.save(service.produce(self.tracks), self.tracks, keep_audio=True)
        self.assertTrue(report["audio_saved"])
        self.assertEqual(service.get_report(report["id"]), report)
        for i, original in enumerate(self.tracks):
            path = service.directory(report["id"]) / f"{i}.wav"
            info = sf.info(path)
            self.assertEqual((info.channels, info.samplerate, info.subtype), (1, 16000, "PCM_16"))
            np.testing.assert_allclose(audio.read_track(path).data, original.data, atol=1 / 32768)

    def test_bad_inputs_and_incomplete_reports_stay_out_of_history(self):
        bad = self.root / "损坏.flac"
        bad.write_bytes(b"not audio")
        with self.assertRaises(ValueError):
            service.run_files(bad, bad)
        for name in ("report.json", "pending.json"):
            folder = service.directory(("a" if name == "report.json" else "b") * 32)
            folder.mkdir(parents=True)
            (folder / name).write_text("{", encoding="utf8")
        self.assertEqual(service.list_reports(), [])
        with self.assertRaises(ValueError):
            service.get_report("../bad")


if __name__ == "__main__":
    unittest.main()
