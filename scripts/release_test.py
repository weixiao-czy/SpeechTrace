"""Smoke test the packaged Codex config, MCP executable and desktop app together."""
import asyncio
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time
import tomllib

import httpx
from mcp import ClientSession, StdioServerParameters, stdio_client

root = Path(__file__).resolve().parents[1]
output = root / "output"
cfg = tomllib.loads((output / "speechtrace-mcp.toml").read_text("utf8"))["mcp_servers"]["speechtrace"]
assert cfg == json.loads((output/"speechtrace-mcp.json").read_text("utf8"))["mcpServers"]["speechtrace"]


async def test_mcp(home):
    params = StdioServerParameters(**cfg, cwd=home, env={"SPEECHTRACE_HOME": str(home)})
    async with stdio_client(params) as streams, ClientSession(*streams, read_timeout_seconds=60) as client:
        await client.initialize()
        assert len((await client.list_tools()).tools) == 7
        result = await client.call_tool("run_audio_test", {
            "reference_path": "reference.wav", "capture_path": "loopback.wav", "label": "示例复测"
        })
        assert not result.is_error, result.content
        report = result.structured_content
        assert report["alignment"]["offset_ms"] == 128
        assert [e["kind"] for e in report["events"]] == ["dropout", "clipping"]
        assert report["events"][0]["start_ms"] == 3000 and report["events"][0]["end_ms"] == 4000
        return report


def test_desktop(home, report):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    ui = subprocess.Popen([output/"SpeechTrace"/"SpeechTrace.exe", "--no-browser", "--port", str(port)],
                          cwd=home, env=dict(os.environ, SPEECHTRACE_HOME=str(home)))
    try:
        with httpx.Client(base_url=origin, trust_env=False, timeout=20) as web:
            for _ in range(100):
                try:
                    main = web.get("/")
                    break
                except httpx.ConnectError:
                    assert ui.poll() is None
                    time.sleep(.1)
            else:
                raise TimeoutError("Desktop not ready")
            assert web.get("/reports").status_code == 403
            token = re.search(r'<meta name="session" content="([^"]+)"', main.text)[1]
            web.headers.update({"x-speechtrace":token})
            assert web.get("/reports",headers={"host":"test.invalid"}).status_code==403
            assert web.get("/reports",headers={"origin":"https://test.invalid"}).status_code==403
            assert web.post("/language?value=en").status_code==403
            assert web.post("/language?value=invalid",headers={"origin":origin}).status_code==400
            for lang in ("en", "zh-CN"):
                assert web.post("/language",params={"value":lang},headers={"origin":origin}).status_code==204
                assert f'data-language="{lang}"' in web.get("/").text
            assert web.get("/reports").json()[0]["id"] == report["id"]
            item = web.get("/report",params={"id":report["id"]}).json()
            assert item["report"] == report and not item["playable"]
            assert web.get("/audio",params={"id":report["id"],"track":0}).status_code == 404
            config = web.get("/config").json()
            assert Path(config["command"]).samefile(cfg["command"])
            assert Path(config["root"]).samefile(cfg["args"][-1])
            assert not config["models"]
            outputs = web.get("/outputs").json()
            assert isinstance(outputs,list)
            signal = (root/"examples"/"reference.wav").read_bytes()
            # Never consent to playback in the release suite.
            no_consent = web.post("/diagnose",headers={"origin":origin},data={"mode":"loopback"},
                                  files={"reference":("a.wav",signal)})
            assert no_consent.status_code==400 and "确认" in no_consent.json()["error"]
            print("Shared report OK. Output count:",len(outputs))
    finally:
        ui.terminate()
        ui.wait(timeout=15)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=root/"temp") as tmp:
        test_desktop(Path(tmp), asyncio.run(test_mcp(Path(tmp))))
