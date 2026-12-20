"""Exercise the actual stdio server with the official SDK and synthetic audio only."""
import asyncio
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.server.mcpserver.exceptions import ToolError

from speechtrace.mcp_server import _audio_path, _local_path


def write_fixture(root: Path) -> None:
    rate = 16_000
    reference = np.random.default_rng(42).integers(-6000, 6000, rate * 5, dtype="<i2")
    capture = reference.copy()
    capture[2 * rate:2 * rate + 5600] = 0  # 350 ms of silence over an active signal
    for name, audio in [
        ("参考.wav", reference),
        ("stage1.wav", np.pad(reference, (1280, 0))),  # 80 ms delay
        ("stage2.wav", np.pad(capture, (1280, 0))),  # same delay plus silence
        ("recording.WAV", np.pad(capture, (1920, 0))),  # 120 ms delay
    ]:
        with wave.open(str(root / name), "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            wav.writeframes(audio.tobytes())


class InputBoundaryTests(unittest.TestCase):
    def test_reject_special_paths(self):
        for name in [
            "../test.wav", r"sub\..\test.wav", r"\\server\dir\test.wav",
            "//server/share/test.wav", r"\\?\C:\test.wav", "C:local.wav",
            "stream.wav:meta.wav", "x\0.wav", "x.wav ", "",
        ]:
            with self.subTest(name=name), self.assertRaises(ToolError):
                _local_path(name)

    def test_root_and_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            root = parent / "input"
            root.mkdir()
            (parent / "outside.wav").touch()
            for name in ["fixture.flac", "audio.ogg", "audio.MP3", "test.wav"]:
                (root / name).touch()
                self.assertEqual(_audio_path(root, name), root / name)
            (root / "text.txt").touch()
            (root / "dir.wav").mkdir()
            for name in [str(parent / "outside.wav"), "dir.wav", "text.txt", "missing.wav"]:
                with self.subTest(name=name), self.assertRaises(ToolError):
                    _audio_path(root, name)

    def test_link_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            root = parent / "input"
            root.mkdir()
            (parent / "outside.wav").touch()
            try:
                (root / "linked").symlink_to(parent, target_is_directory=True)
            except OSError:
                self.skipTest("This account cannot create symbolic links")
            with self.assertRaises(ToolError):
                _audio_path(root, "linked/outside.wav")


class StdioTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            root = folder / "input 音频"
            root.mkdir()
            write_fixture(root)
            # Supply a built executable to repeat exactly this test on the release.
            exe = os.environ.get("SPEECHTRACE_MCP_EXE")
            params = StdioServerParameters(
                command=exe or sys.executable,
                args=([] if exe else ["-m", "speechtrace.mcp_server"]) + ["--root", str(root)],
                cwd=Path(__file__).resolve().parents[1],
                env={"SPEECHTRACE_HOME": str(folder / "state")},
            )
            asyncio.run(self.check_session(params, root))

    async def check_session(self, params, root):
        async with stdio_client(params) as streams, ClientSession(*streams, read_timeout_seconds=45) as session:
            initialized = await session.initialize()
            self.assertEqual(initialized.server_info.name, "speechtrace")
            tools = {tool.name: tool for tool in (await session.list_tools()).tools}
            self.assertEqual(set(tools), {
                "run_audio_test", "inspect_audio_gaps", "compare_transcripts",
                "analyze_latency", "list_reports", "get_diagnostic_report", "compare_reports",
            })
            self.assertFalse(tools["run_audio_test"].annotations.read_only_hint)
            self.assertTrue(tools["list_reports"].annotations.read_only_hint)

            async def call(name, **options):
                result = await session.call_tool(name, options)
                self.assertFalse(result.is_error, result.content)
                self.assertIsInstance(result.structured_content, dict)
                return result.structured_content

            denied = await session.call_tool("run_audio_test", {
                "reference_path": "../private.wav", "capture_path": "recording.WAV",
            })
            self.assertTrue(denied.is_error)
            self.assertNotIn(str(root), denied.content[0].text)
            for invalid in ["../bad", "0" * 32]:
                error = await session.call_tool("get_diagnostic_report", {"report_id": invalid})
                self.assertTrue(error.is_error)
            texts = {"reference_text": "采集对齐测试", "capture_text": "采集测试"}
            diff = await call("compare_transcripts", **texts)
            self.assertEqual(diff["missing"], 2)
            tracks = {"reference_path": "参考.wav", "capture_path": str(root / "recording.WAV")}
            for invalid_paths in [["stage1.wav", "../outside.wav"], ["stage1.wav"] * 4]:
                result = await session.call_tool(
                    "run_audio_test", dict(tracks, intermediate_paths=invalid_paths)
                )
                self.assertTrue(result.is_error)
            self.assertFalse((await call("list_reports"))["reports"])
            diagnostic = await call("run_audio_test", **tracks, **texts)
            report_id = diagnostic["id"]
            self.assertEqual((await call("list_reports"))["reports"][0]["id"], report_id)
            report = await call("get_diagnostic_report", report_id=report_id)
            self.assertEqual(report, diagnostic)
            self.assertEqual(report["transcript"], diff)
            self.assertFalse(report["audio_saved"])
            latency = await call("analyze_latency", report_id=report_id)
            self.assertEqual(latency["alignment"], report["alignment"])
            self.assertAlmostEqual(latency["alignment"]["offset_ms"], 120, delta=10)
            gaps = await call("inspect_audio_gaps", report_id=report_id)
            self.assertIn("dropout", {event["kind"] for event in gaps["events"]})

            stages = await call("run_audio_test", **tracks, label="多阶段采集",
                                intermediate_paths=["stage1.wav", "stage2.wav"])
            self.assertEqual(stages["label"], "多阶段采集")
            details = await call("inspect_audio_gaps", report_id=stages["id"])
            first, second = details["intermediate"]
            self.assertFalse(first["events"])
            self.assertEqual(second["track"]["name"], "stage2.wav")
            event = second["events"][0]
            self.assertEqual(event["kind"], "dropout")
            self.assertAlmostEqual(event["start_ms"], 2000, delta=15)
            self.assertAlmostEqual(event["end_ms"], 2350, delta=15)
            latency = await call("analyze_latency", report_id=stages["id"])
            self.assertEqual(latency["lead_in_ms"], 0)
            for stage in latency["intermediate"]:
                self.assertAlmostEqual(stage["alignment"]["offset_ms"], 80, delta=10)

            comparison = await call("compare_reports", baseline_id=report_id, candidate_id=stages["id"])
            deltas = {m["key"]: m["delta"] for m in comparison["metrics"]}
            self.assertEqual(deltas["gap_ms"], 0)
            self.assertIsNone(deltas["missing_words"])
            error = await session.call_tool("compare_reports", {
                "baseline_id": report_id, "candidate_id": report_id,
            })
            self.assertTrue(error.is_error)
