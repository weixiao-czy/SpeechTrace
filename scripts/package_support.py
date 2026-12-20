"""Stage the portable build's user guide, example MCP snippets and dependency notices."""
import json
import sys
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
from shutil import copyfile

root = Path(__file__).resolve().parents[1]
target = Path(sys.argv[1]).resolve()
if not (target / "SpeechTrace-MCP.exe").is_file():
    raise FileNotFoundError(target)
# Snippets outside the installation folder refer to the portable build only.
command = str(target / "SpeechTrace-MCP.exe")
args = ["--root", str(target / "_internal" / "examples")]
if target.parent == root / "output":
    (target.parent / "speechtrace-mcp.toml").write_text(
        '[mcp_servers.speechtrace]\ncommand = '+json.dumps(command, ensure_ascii=False)+
        '\nargs = '+json.dumps(args, ensure_ascii=False)+'\n', "utf8")
    (target.parent / "speechtrace-mcp.json").write_text(json.dumps(
        {"mcpServers": {"speechtrace": {"command": command, "args": args}}},
        ensure_ascii=False, indent=2), "utf8")
for name in ["README.md", "README.zh-CN.md"]:
    guide = (root / name).read_text("utf8").replace("](examples/", "](_internal/examples/")
    (target / name).write_text(guide, "utf8")
assets = Path("docs/assets")
(target / assets).mkdir(parents=True, exist_ok=True)
for image in ["header.svg", "workbench.png", "workbench-zh.png", "download.svg", "download-zh.svg", "preview.webp"]:
    copyfile(root / assets / image, target / assets / image)
notices = target / "notices"
notices.mkdir(exist_ok=True)
copyfile(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python.txt")
packages = """
mcp mcp-types numpy soundcard soundfile soxr cffi pycparser starlette uvicorn
python-multipart anyio sniffio idna httpx2 httpcore2 h11 h2 hpack hyperframe
certifi jsonschema jsonschema-specifications rpds-py referencing attrs typing-extensions
opentelemetry-api importlib-metadata zipp pydantic pydantic-core annotated-types
typing-inspection pyjwt cryptography pywin32 sse-starlette click PyYAML bcrypt
charset-normalizer tzdata pyinstaller
"""
for name in packages.split():
    try:
        dist = distribution(name)
    except PackageNotFoundError:
        continue
    parts = [f"{name} {dist.version}", "https://pypi.org/project/"+name+"/"+dist.version+"/"]
    for file in dist.files or []:
        if file.name.lower().startswith(("license","copying","notice")) and file.suffix != ".py":
            parts.append(file.locate().read_text(encoding="utf8", errors="replace"))
    if len(parts)==2:
        parts.append(dist.metadata.get("License") or dist.metadata.get("License-Expression") or "")
    (notices / f"{name}.txt").write_text("\n\n".join(parts), "utf8")
