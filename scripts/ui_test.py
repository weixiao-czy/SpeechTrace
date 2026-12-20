"""Headless acceptance using a separate local workspace and a muted test browser."""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

PROJECT = Path(__file__).resolve().parents[1]
WEB = PROJECT / "speechtrace/web"
TEMP = PROJECT / "temp"
TEMP.mkdir(exist_ok=True)
DEST = TEMP / f"ui-{time.time_ns()}"
DEST.mkdir()
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
url = f"http://127.0.0.1:{port}/"
cmd = [str(Path(sys.argv[1]).resolve())] if len(sys.argv)>1 else [sys.executable, "ui_entry.py"]
proc = subprocess.Popen([*cmd, "--port", str(port), "--no-browser"], cwd=PROJECT,
                        env=dict(os.environ, SPEECHTRACE_HOME=str(DEST)))
print(DEST, flush=True)
try:
    for _ in range(120):
        try:
            with urlopen(url, timeout=1) as r:
                assert r.status == 200
            break
        except OSError:
            assert proc.poll() is None
            time.sleep(.1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", args=["--mute-audio"])
        page = browser.new_page(viewport={"width":1440, "height":940}, locale="zh-CN")
        page.set_default_timeout(9000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("response", lambda res: print(res.status, res.url,flush=True) if res.status>=400 else None)
        page.goto(url)
        def snap(name):
            page.wait_for_timeout(160)
            page.screenshot(path=TEMP / (name+".png"), full_page=True)
        click = page.click
        def switch_language(expected):
            with page.expect_response(lambda r: "/language?value=" in r.url) as response:
                click("#language")
            assert response.value.status == 204
            assert (DEST / "language.txt").read_text("utf8") == expected
            assert page.locator("html").get_attribute("lang") == expected

        def english_view(name):
            text = page.locator("body").inner_text().replace("中文", "")
            assert not any("\u4e00" <= c <= "\u9fff" for c in text), text
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            snap(name)

        try:
            page.wait_for_selector("#excerpt")
            assert page.inner_text("#heading") == "音频对齐诊断"
            switch_language("en")
            page.reload()
            page.wait_for_selector("#excerpt")
            assert page.inner_text("#heading") == "Audio diagnostics"
            assert "Audio dropout" in page.inner_text("#detail")
            assert "1000 ms" in page.inner_text(".event.active")
            assert "34 dB" in page.inner_text("#detail")
            for width in [1440, 1120, 768, 390, 320]:
                page.set_viewport_size({"width":width, "height":940})
                english_view("en"+str(width))
            page.set_viewport_size({"width":1440,"height":940})
            for control in ("help", "connect", "new"):
                click("#"+control)
                page.wait_for_selector("#modal[open]")
                english_view("en-"+control)
                click("#close")
            click("[data-tab=text]")
            english_view("en-words")
            click("[data-tab=stages]")
            english_view("en-stages")
            click("[data-tab=events]")
            click(".event[data-event='1']")
            click("#plus")
            click("label.toggle")
            page.select_option("#filter","warning")
            switch_language("zh-CN")
            assert "疑似削波" in page.inner_text("#detail")
            switch_language("en")
            assert page.locator("#filter").input_value()=="warning"
            assert "09.800" in page.inner_text("#elapsed")
            assert page.inner_text("#scale")=="2×"
            assert not page.locator("#align").is_checked()
            assert "Possible clipping" in page.inner_text("#detail")
            click("#export")
            with page.expect_download() as download:
                click("[data-export=html]")
            download.value.save_as(DEST/"english.html")
            exported = (DEST/"english.html").read_text("utf8")
            assert 'lang="en"' in exported and "Audio dropout" in exported
            assert not any("\u4e00" <= c <= "\u9fff" for c in exported), exported
            switch_language("zh-CN")
            page.reload()
            page.wait_for_selector("#excerpt")
            for width in [1440, 1120, 768, 390]:
                page.set_viewport_size({"width":width, "height":940})
                snap("ui"+str(width))
                assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.set_viewport_size({"width":1360,"height":880})
            click("#play")
            expect(page.locator("#elapsed")).not_to_have_text("00:00.000")
            click("#play")
            click(".event[data-event='1']")
            assert "09.800" in page.inner_text("#elapsed")
            click("#excerpt")
            page.wait_for_selector('#play[aria-label="暂停"]')
            click("#play")
            click("#plus")
            assert page.inner_text("#scale")=="2×"
            page.wait_for_timeout(220)
            page.screenshot(path=TEMP / "zoom.png",full_page=False)
            assert page.locator("#scroll").evaluate("(e)=>e.scrollLeft>0")
            click("#fit")
            click("label.toggle")
            assert page.inner_text("#length")=="00:13.578"
            click("[data-tab=text]")
            assert "compare the original" in page.inner_text("mark")
            snap("text")
            click("[data-tab=stages]")
            click("[data-stage='0']")
            page.select_option("#filter","warning")
            assert page.locator("button.event").count()==1
            click("#connect")
            click("#json")
            assert "speechtrace" in json.loads(page.inner_text("#snippet"))["mcpServers"]
            snap("mcp")
            click("#close")
            for kind in ("html","json"):
                click("#export")
                with page.expect_download() as d:
                    click("[data-export="+kind+"]")
                path = DEST/("report."+kind)
                d.value.save_as(path)
                assert "128" in path.read_text(encoding="utf8")
            click("#new")
            snap("job")
            click("#loop")
            expect(page.locator("#deviceinfo")).not_to_contain_text("正在", timeout=15000)
            snap("loop")
            click("#files")
            page.set_input_files("[name=reference]",WEB/"demo.wav")
            page.set_input_files("[name=capture]",WEB/"demo.wav")
            page.set_input_files("[name=stage0]",WEB/"demo.wav")
            page.fill("[name=label]", "对照 A")
            click("#job > details > summary")
            page.fill("[name=reference_text]", "我在做对照")
            page.fill("[name=capture_text]", "我做对照")
            click("#run")
            page.wait_for_selector("#modal", state="hidden")
            click("[data-tab=stages]")
            assert page.locator("button.stage").count()==2
            click("[data-tab=text]")
            assert "在" in page.inner_text("mark")
            click("#history")
            page.wait_for_selector("button.hist")
            snap("history")
            click("button.hist")
            page.wait_for_selector("#play:not([disabled])")
            click("#new")
            page.set_input_files("[name=reference]",WEB/"demo.wav")
            page.set_input_files("[name=capture]",{"name":"bad.wav","mimeType":"audio/wav","buffer":b"invalid"})
            click("#run")
            expect(page.locator("#problem")).not_to_be_empty()
            snap("error")
            assert "解码" in page.inner_text("#problem")
            click("#cancel")
            switch_language("en")
            click("#new")
            page.set_input_files("[name=reference]",WEB/"demo.wav")
            page.set_input_files("[name=capture]",{"name":"bad.wav","mimeType":"audio/wav","buffer":b"invalid"})
            click("#run")
            expect(page.locator("#problem")).to_contain_text("decode audio")
            click("#cancel")
            switch_language("zh-CN")
            page.reload()
            click("#history")
            click("button.hist")
            page.wait_for_selector("#play:disabled")
            assert "无法回听" in page.inner_text("#playnote")
            click("#new")
            page.fill("[name=label]", "对照 B")
            page.set_input_files("[name=reference]",WEB/"demo.wav")
            page.set_input_files("[name=capture]",PROJECT/"examples/loopback.wav")
            click("[name=keep]")
            click("#run")
            page.wait_for_selector("#modal", state="hidden")
            click("#history")
            click("#compare")
            page.wait_for_selector("#diff td")
            assert "1000" in page.inner_text("#diff")
            snap("comparison")
            click("#close")
            switch_language("en")
            assert "对照 B" in page.inner_text("#archive")
            assert "Shared with MCP" in page.inner_text("#subtitle")
            click("#compare")
            page.wait_for_selector("#diff td")
            assert "Missing audio and dropouts" in page.inner_text("#diff")
            click("#close")
            switch_language("zh-CN")
            page.reload()
            click("#history")
            click('button.hist:has-text("对照 B")')
            page.wait_for_selector("#play:not([disabled])")
            click("#play")
            expect(page.locator("#elapsed")).not_to_have_text("00:00.000")
            click("#play")
            page.goto((DEST/"report.html").as_uri())
            snap("exported")
            assert "compare the original" in page.inner_text("mark")
            print("Browser errors:",errors)
            assert not [e for e in errors if "400" not in e]
            print("Passed UI acceptance")
        except Exception:
            print("Browser errors:",errors,flush=True)
            snap("failure")
            raise
        finally:
            browser.close()
finally:
    proc.terminate()
    proc.wait(timeout=20)
