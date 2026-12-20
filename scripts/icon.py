"""Render the app's vector mark at standard Windows icon sizes."""
import struct
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser = p.chromium.launch(channel='msedge')
    page = browser.new_page()
    svg = (root / "speechtrace/web/logo.svg").read_text(encoding="utf8")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    data = b""
    for size in sizes:
        page.set_viewport_size({"width": size, "height": size})
        page.set_content('<style>body{margin:0}svg{display:block}</style>' + svg)
        image = page.screenshot(omit_background=True)
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(image),
                              6 + len(sizes) * 16 + len(data))
        data += image
    browser.close()
    (root / 'scripts/app.ico').write_bytes(header + data)
