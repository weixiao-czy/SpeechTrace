"""Local UI server. Files enter through the browser picker, never by server path."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from . import asr, devices, service, regression
from .audio import RATE, Track, decode
from .service import WEB


def saved_language():
    try:
        value = (service.home() / "language.txt").read_text("utf8").strip()
    except (OSError, UnicodeError):
        return "auto"
    return value if value in ("zh-CN", "en") else "auto"


def save_language(value):
    folder = service.home()
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False, encoding="utf8") as f:
        f.write(value)
    os.replace(f.name, folder / "language.txt")


def config():
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        command = str(exe.with_name("SpeechTrace-MCP.exe"))
        root = WEB.parent.parent / "examples"
        args = []
    else:
        command = str(exe)
        root = WEB.parent.parent / "examples"
        args = [str(WEB.parent.parent / "mcp_entry.py")]
    return {"command": command, "args": args, "root": str(root),
            "storage": str(service.home() / "reports"), "models": asr.models()}


class Workspace:
    def __init__(self):
        self.active = None
        self.busy = threading.Lock()
        self.last_seen = time.monotonic()

    def open(self, report_id):
        if report_id == "demo":
            report, tracks = service.demo()
            self.active = (report, tracks)
        elif self.active and self.active[0]["id"] == report_id:
            report, tracks = self.active
        else:
            report = service.get_report(report_id)
            path = service.directory(report_id)
            return {"report": report, "waves": json.loads((path / "waves.json").read_text("utf8")),
                    "playable": report["audio_saved"] and (path / "0.wav").is_file()}
        return {"report": report, "waves": [t.envelope() for t in tracks], "playable": True}

    def listen(self, report_id, index):
        if not 0 <= index <= 4:
            raise ValueError("音轨编号无效。")
        current = self.active
        if current and current[0]["id"] == report_id:
            return current[1][index].wav()
        return (service.directory(report_id) / f"{index}.wav").read_bytes()

    def diagnose(self, form):
        def track(key):
            f = form.get(key)
            if not isinstance(f, UploadFile):
                raise ValueError("缺少必要音频文件。")
            return decode(f.filename or "", f.file)

        ref = track("reference")
        source = form.get("mode")
        if source == "loopback":
            if form.get("confirm") != "yes":
                raise ValueError("请确认回环播放和采集范围。")
            signal, rate = devices.loopback(ref.data, RATE, form.get("device") or None)
            tracks = [ref, Track("WASAPI 回环采集", signal, rate)]
        elif source == "files":
            tracks = [ref, *[track(f"stage{i}") for i in range(3) if f"stage{i}" in form],
                      track("capture")]
        else:
            raise ValueError("请选择诊断方式。")
        report = service.produce(tracks, source=source, label=form.get("label", ""),
                                 model=form.get("model", ""),
                                 texts=(form.get("reference_text", ""), form.get("capture_text", "")))
        service.save(report, tracks, form.get("keep") == "yes")
        self.active = (report, tracks)
        return self.open(report["id"])


def make_app(port: int, state: Workspace):
    token = secrets.token_urlsafe(32)
    origin = f"http://127.0.0.1:{port}"
    assets = {"app.js": "text/javascript", "i18n.js": "text/javascript",
              "style.css": "text/css", "logo.svg": "image/svg+xml"}

    async def get(request):
        path = request.path_params["path"]
        if not path:
            page = (WEB / "index.html").read_text("utf8").replace("{{SESSION}}", token)
            return Response(page.replace("{{LANGUAGE}}", saved_language()), media_type="text/html")
        if path in assets:
            return Response((WEB / path).read_bytes(), media_type=assets[path])
        if not secrets.compare_digest(request.headers.get("x-speechtrace", ""), token):
            return Response(status_code=403)
        state.last_seen = time.monotonic()
        query = request.query_params
        if path == "ping":
            return Response(status_code=204)
        if path == "config":
            return JSONResponse(config())
        if path == "outputs":
            return JSONResponse(await run_in_threadpool(devices.outputs))
        if path == "reports":
            return JSONResponse(await run_in_threadpool(service.list_reports))
        if path == "compare":
            def compare():
                return regression.compare(service.get_report(query["baseline"]),
                                          service.get_report(query["candidate"]))
            return JSONResponse(await run_in_threadpool(compare))
        if path == "report":
            return JSONResponse(await run_in_threadpool(state.open, query.get("id", "demo")))
        if path == "audio":
            data = await run_in_threadpool(state.listen, query["id"], int(query["track"]))
            return Response(data, media_type="audio/wav")
        return Response(status_code=404)

    async def post(request):
        if (request.headers.get("origin") != origin
                or not secrets.compare_digest(request.headers.get("x-speechtrace", ""), token)):
            return Response(status_code=403)
        if request.url.path == "/language":
            value = request.query_params.get("value")
            if value not in ("zh-CN", "en"):
                return Response(status_code=400)
            await run_in_threadpool(save_language, value)
            return Response(status_code=204)
        if not 0 < int(request.headers.get("content-length", "0")) <= 160 * 1024**2:
            return JSONResponse({"error": "请将所有文件的总大小控制在 160 MB 以内。"}, status_code=413)
        if not state.busy.acquire(blocking=False):
            return JSONResponse({"error": "已有任务在运行，请等待完成。"}, status_code=409)
        try:
            async with request.form(max_files=5, max_fields=12, max_part_size=100000) as form:
                return JSONResponse(await run_in_threadpool(state.diagnose, form))
        finally:
            state.last_seen = time.monotonic()
            state.busy.release()

    app = Starlette(routes=[Route("/diagnose", post, methods=["POST"]),
                            Route("/language", post, methods=["POST"]), Route("/{path:path}", get)])

    async def guard(request, call_next):
        if request.headers.get("host") != origin[7:] or request.headers.get("origin", origin) != origin:
            return Response(status_code=403)
        try:
            response = await call_next(request)
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        except (KeyError, IndexError, FileNotFoundError):
            return JSONResponse({"error": "找不到该报告或音频，请刷新后重试。"}, status_code=404)
        except OSError:
            return JSONResponse({"error": "无法读取或存储报告，请检查目录权限及剩余空间。"}, status_code=500)
        response.headers.update({
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        })
        return response
    app.add_middleware(BaseHTTPMiddleware, dispatch=guard)
    return app


def _open(url):
    for location in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        edge = Path(os.getenv(location, "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_absolute() and edge.is_file():
            subprocess.Popen([str(edge), "--app=" + url, "--window-size=1440,960"])
            return
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="SpeechTrace")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    workspace = Workspace()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", args.port))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(make_app(port, workspace), log_config=None,
                                access_log=False, ws="none", loop="asyncio", http="h11"))
        url = f"http://127.0.0.1:{port}/"
        if sys.stdout:
            print(url, flush=True)
        if not args.no_browser:
            def desktop():
                while not server.started:
                    time.sleep(.1)
                _open(url)
                while time.monotonic() - workspace.last_seen < 100 or workspace.busy.locked():
                    time.sleep(5)
                server.should_exit = True
            threading.Thread(target=desktop, daemon=True).start()
        server.run(sockets=[sock])
