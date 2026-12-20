"""Shared report schema and job logic for the UI and stdio MCP."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np

from . import __version__, dsp
from .audio import RATE, Track, read_track

WEB = Path(__file__).parent / "web"
TOKEN = re.compile(r"[\u3400-\u9fff]|[a-zA-Z0-9]+(?:['’][a-zA-Z]+)?|[^\W_]", re.UNICODE)


def compare_transcripts(reference_text: str, capture_text: str) -> dict:
    """Diff Chinese characters and Latin words, preserving punctuation in originals."""
    def split(text):
        if not isinstance(text, str) or len(text) > 20000:
            raise ValueError("每段文本最多 20000 个字符。")
        parts = list(TOKEN.finditer(text))
        if len(parts) > 5000:
            raise ValueError("每段转写最多 5000 个字词。")
        return parts

    a, b = split(reference_text), split(capture_text)
    matcher = difflib.SequenceMatcher(None, [m[0].casefold() for m in a],
                                       [m[0].casefold() for m in b], autojunk=False)
    missing = added = replaced = 0
    changes = []
    for tag, i, j, k, l in matcher.get_opcodes():
        if tag == "equal":
            continue
        replaced += min(j-i, l-k)
        missing += max(0, j-i-l+k)
        added += max(0, l-k-j+i)
        changes.append({
            "kind": tag, "reference_index": i, "capture_index": k,
            "reference": reference_text[a[i].start():a[j-1].end()] if i < j else "",
            "capture": capture_text[b[k].start():b[l-1].end()] if k < l else "",
            "reference_span": [a[i].start(), a[j-1].end()] if i < j else None,
            "capture_span": [b[k].start(), b[l-1].end()] if k < l else None,
        })
    return {"reference": reference_text, "capture": capture_text, "changes": changes,
            "missing": missing, "added": added, "replaced": replaced}


def _attach_times(diff, words):
    positions = [w for w in words for _ in TOKEN.finditer(w["text"])]
    for change in diff["changes"]:
        index = change["reference_index"]
        count = len(TOKEN.findall(change["reference"]))
        if count and index + count <= len(positions):
            change.update(start_ms=positions[index]["start_ms"],
                          end_ms=positions[index + count - 1]["end_ms"])


def produce(tracks: list[Track], *, source="files", texts=("", ""), model="", label=""):
    if not 2 <= len(tracks) <= 5:
        raise ValueError("请提供参考轨、采集轨和最多三条中间轨。")
    reference, capture = tracks[0], tracks[-1]
    stages = []
    for track in tracks[1:]:
        result = dsp.analyze(reference.data, track.data, RATE)
        events = result.pop("events")
        stages.append({"track": track.describe(), "alignment": result, "events": events})
    transcript = None
    if model:
        from .asr import transcribe_pair
        a, b = transcribe_pair(reference.data, capture.data, RATE, model)
        transcript = compare_transcripts(a["text"], b["text"])
        _attach_times(transcript, a["words"])
        transcript["model"] = model
    elif any(texts):
        transcript = compare_transcripts(*texts)
    return {
        "version": __version__, "id": uuid.uuid4().hex, "source": source,
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
        "label": label.strip()[:80] or reference.name,
        "analysis_rate": RATE, "reference": reference.describe(),
        "reference_key": hashlib.sha256(reference.data.astype("<f4", copy=False)).hexdigest(),
        "capture": stages[-1]["track"], "alignment": stages[-1]["alignment"],
        "events": stages[-1]["events"], "intermediate": stages[:-1], "transcript": transcript,
        "lead_in_ms": 200 if source == "loopback" else 0,
    }


def demo():
    ref = read_track(WEB / "demo.wav")
    ref.name = "reference.wav"
    y = ref.data.copy()
    y[3000 * 16:4000 * 16] = 0
    y[9800 * 16:10300 * 16] = np.clip(y[9800 * 16:10300 * 16] * 8, -1, 1)
    cap = Track("loopback.wav", np.pad(y, (128 * 16, 0)))
    text = ("Welcome to the audio test. Today we will compare the original recording with the "
            "captured signal. Watch the waveform for any missing words. Listen carefully for "
            "distortion near the end of this sentence.")
    # Cached, local faster-whisper small output on this exact synthetic pair.
    recorded = ("Welcome to the audio test. Today we will Recording with the captured signal. "
                "Watch the waveform for any missing words Listen carefully for distortion "
                "near the end of this sentence")
    report = produce([ref, cap], source="demo", texts=(text, recorded),
                     label="回环采集测试")
    report["transcript"]["model"] = "small（预先转写）"
    report["transcript"]["changes"][0].update(start_ms=3000, end_ms=3920)
    return report, [ref, cap]


def home():
    default = Path(os.getenv("LOCALAPPDATA", Path.home())) / "SpeechTrace"
    return Path(os.getenv("SPEECHTRACE_HOME", default)).absolute()


def directory(report_id: str):
    if not re.fullmatch("[0-9a-f]{32}", report_id):
        raise ValueError("报告编号无效。")
    return home() / "reports" / report_id


def save(report, tracks, keep_audio=False):
    path = directory(report["id"])
    path.mkdir(parents=True, exist_ok=False)
    for i, track in enumerate(tracks):
        if keep_audio:
            (path / f"{i}.wav").write_bytes(track.wav())
    report["audio_saved"] = keep_audio
    (path / "waves.json").write_text(json.dumps([t.envelope() for t in tracks]), encoding="utf8")
    data = json.dumps(report, ensure_ascii=False, allow_nan=False)
    # A report only becomes visible after all sidecars are ready.
    temp = path / "pending.json"
    temp.write_text(data, encoding="utf8")
    temp.replace(path / "report.json")
    return report


def run_files(reference_path: Path, capture_path: Path, reference_text="", capture_text="",
              intermediate_paths: list[Path] | None = None, label: str = ""):
    if len(intermediate_paths or []) > 3:
        raise ValueError("最多三条中间轨。")
    tracks = [read_track(p) for p in [reference_path, *(intermediate_paths or []), capture_path]]
    return save(produce(tracks, source="mcp", texts=(reference_text, capture_text), label=label), tracks)


def get_report(report_id):
    return json.loads((directory(report_id) / "report.json").read_text(encoding="utf8"))


def list_reports():
    summaries = []
    for path in (home() / "reports").glob("*/report.json"):
        try:
            r = get_report(path.parent.name)
            summaries.append({"id": r["id"], "created": r["created"], "label": r["label"],
                              "source": r["source"], "reference": r["reference"]["name"],
                              "reference_key": r.get("reference_key"),
                              "capture": r["capture"]["name"], "events": len(r["events"]),
                              "offset_ms": r["alignment"]["offset_ms"],
                              "confidence": r["alignment"]["confidence"]})
        except (ValueError, OSError, KeyError, TypeError):
            continue
    return sorted(summaries, key=lambda s: s["created"], reverse=True)
