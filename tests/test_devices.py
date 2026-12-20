"""No test here opens a real audio stream, loads a model, or needs a network."""

from pathlib import Path
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from speechtrace import asr, devices


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.speaker = MagicMock(id="endpoint-1")
        self.speaker.name = "扬声器"
        self.monitor = MagicMock(id=self.speaker.id, isloopback=True)
        self.physical = MagicMock(id=self.speaker.id, isloopback=False)
        self.sc = MagicMock()
        self.sc.default_speaker.return_value = self.speaker
        self.sc.all_speakers.return_value = [self.speaker]
        self.sc.all_microphones.return_value = [self.physical, self.monitor]
        self.ole = MagicMock()
        self.ole.CoInitializeEx.return_value = 0
        com = patch.object(devices.ctypes, "windll", Obj(ole32=self.ole), create=True)
        com.start()
        self.addCleanup(com.stop)

    def test_outputs_only_enumerates(self):
        self.assertEqual(devices._outputs(self.sc), [
            {"id": self.speaker.id, "name": "扬声器", "default": True}
        ])
        self.speaker.player.assert_not_called()
        self.sc.all_microphones.assert_not_called()

    def test_capture_order_padding_and_downmix(self):
        rate = 16000
        signal = np.ones(rate, dtype=np.float32)
        timeline = []
        recorder = self.monitor.recorder.return_value
        stream = recorder.__enter__.return_value
        recorder.__enter__.side_effect = lambda: timeline.append("open") or stream
        stream.record.side_effect = lambda numframes: np.tile(
            np.array([0.1, 0.3], np.float32), (numframes, 1)
        )
        player = self.speaker.player.return_value.__enter__.return_value
        player.play.side_effect = lambda _: timeline.append("play")

        recorded, actual_rate = devices._run_test(self.sc, signal, rate, None)
        self.assertEqual(timeline, ["open", "play"])
        self.assertEqual(actual_rate, rate)
        self.assertEqual(recorded.dtype, np.float32)
        self.assertEqual(len(recorded), 25600)
        np.testing.assert_allclose(recorded, 0.2)
        padded = player.play.call_args.args[0]
        np.testing.assert_array_equal(padded[:3200], 0)
        np.testing.assert_allclose(padded[3200:19200], 0.3)
        np.testing.assert_array_equal(padded[19200:], 0)
        np.testing.assert_array_equal(signal, 1)
        self.physical.recorder.assert_not_called()
        self.ole.CoUninitialize.assert_called_once()

    def test_disappearing_loopback_never_uses_microphone_or_plays(self):
        self.sc.all_microphones.return_value = [self.physical]
        with self.assertRaisesRegex(RuntimeError, "回环端点"):
            devices._run_test(self.sc, np.ones(500), 16000, self.speaker.id)
        self.speaker.player.return_value.__enter__.return_value.play.assert_not_called()
        self.physical.recorder.assert_not_called()
        self.ole.CoUninitialize.assert_called_once()

    def test_no_fuzzy_output_match(self):
        with self.assertRaisesRegex(RuntimeError, "不可用"):
            devices._run_test(self.sc, np.ones(500), 16000, "endpoint")
        self.speaker.player.assert_not_called()

    def test_invalid_audio_and_concurrent_requests_never_open_device(self):
        with patch.object(devices, "_isolated") as run:
            for audio in ([], [np.nan], [[0, 1]], np.zeros(121 * 8000)):
                with self.assertRaises(ValueError):
                    devices.loopback(audio, 8000)
            with devices._busy, self.assertRaisesRegex(RuntimeError, "已有"):
                devices.loopback(np.ones(100), 16000)
            run.assert_not_called()

    def test_driver_timeout_terminates_child(self):
        ctx = MagicMock()
        receive = MagicMock()
        ctx.Pipe.return_value = (receive, MagicMock())
        receive.poll.return_value = False
        with patch.object(devices.sys, "platform", "win32"), \
                patch.object(devices.mp, "get_context", return_value=ctx):
            with self.assertRaisesRegex(RuntimeError, "超时"):
                devices.outputs()
        ctx.Process.return_value.terminate.assert_called_once()
        receive.recv.assert_not_called()


class ASRTests(unittest.TestCase):
    def test_reject_uncached_path_and_wrong_rate(self):
        signal = np.ones(8000)
        with patch.object(asr, "_cached_models", return_value={}):
            with self.assertRaisesRegex(ValueError, "Whisper"):
                asr.transcribe_pair(signal, signal, 16000, "../other")
            with self.assertRaisesRegex(ValueError, "16 kHz"):
                asr.transcribe_pair(signal, signal, 8000, "small")

    def test_tokenizer_required_even_when_weights_exist(self):
        folder = MagicMock()
        folder.__truediv__.return_value.stat.return_value.st_size = 500_000_000
        folder.__truediv__.return_value.is_file.return_value = True
        self.assertTrue(asr._complete(folder))
        missing = MagicMock()
        missing.is_file.return_value = False
        folder.__truediv__.side_effect = lambda name: (
            missing if name == "tokenizer.json" else folder.__truediv__.return_value
        )
        self.assertFalse(asr._complete(folder))

    def test_offline_model_and_reference_language(self):
        backend = MagicMock()
        transcribe = backend.WhisperModel.return_value.transcribe
        segment = Obj(text="录音", words=[Obj(word="录音", start=0.125, end=0.5)])
        transcribe.return_value = ([segment], Obj(language="zh"))
        path = Path("snapshot")
        with patch.object(asr, "_cached_models", return_value={"small": path}), \
                patch.object(asr.importlib, "import_module", return_value=backend):
            a, b = asr.transcribe_pair(np.ones(16000), np.ones(16000), 16000, "small")
        self.assertEqual(backend.WhisperModel.call_args.args, (str(path),))
        self.assertTrue(backend.WhisperModel.call_args.kwargs["local_files_only"])
        self.assertEqual(transcribe.call_args_list[1].kwargs["language"], "zh")
        self.assertEqual(a, b)
        self.assertEqual(a["words"], [{"text": "录音", "start_ms": 125, "end_ms": 500}])

    def test_silence_does_not_invent_words(self):
        engine = MagicMock()
        result, _ = asr._decode(engine, np.zeros(16000))
        self.assertEqual(result, {"text": "", "words": []})
        engine.transcribe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
