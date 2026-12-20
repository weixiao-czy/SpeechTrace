"""Optional local ASR for comparable reference / capture transcripts."""

import importlib
import importlib.util
import os
from pathlib import Path
from threading import Lock

import numpy as np

_busy = Lock()
_PREFIX = "models--Systran--faster-whisper-"


def _hub_cache() -> Path:
    cache = Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache"))
    home = Path(os.getenv("HF_HOME", cache / "huggingface"))
    hub = os.getenv("HUGGINGFACE_HUB_CACHE", home / "hub")
    return Path(os.getenv("HF_HUB_CACHE", hub)).expanduser()


def _complete(folder: Path) -> bool:
    # In particular, a missing tokenizer triggers an online fallback in
    # faster-whisper even when the model directory itself is local.
    def present(name):
        path = folder / name
        return path.is_file() and path.stat().st_size > 0

    try:
        return (
            present("model.bin") and (folder / "model.bin").stat().st_size > 10_000_000
            and present("config.json") and present("tokenizer.json")
            and (present("vocabulary.txt") or present("vocabulary.json"))
        )
    except OSError:
        return False


def _cached_models() -> dict[str, Path]:
    result = {}
    for repo in _hub_cache().glob(_PREFIX + "*"):
        try:
            snapshots = sorted(
                (repo / "snapshots").glob("*"), key=lambda p: p.stat().st_mtime, reverse=True
            )
            for snapshot in snapshots:
                if _complete(snapshot):
                    result[repo.name.removeprefix(_PREFIX)] = snapshot
                    break
        except OSError:
            continue
    return result


def models() -> list[str]:
    """Only offer installed models when the optional ASR backend is present."""
    if importlib.util.find_spec("faster_whisper") is None:
        return []
    installed = _cached_models()
    return sorted(installed, key=lambda name: (installed[name] / "model.bin").stat().st_size)


def _decode(engine, audio, language=None):
    if np.abs(audio).max() < 1e-6:
        return {"text": "", "words": []}, language
    segments, info = engine.transcribe(
        audio, language=language, word_timestamps=True, beam_size=3,
        temperature=0.0, condition_on_previous_text=False, vad_filter=False,
    )
    text, words = [], []
    for segment in segments:
        text.append(segment.text)
        for word in segment.words or ():
            words.append({
                "text": word.word,
                "start_ms": round(float(word.start) * 1000, 1),
                "end_ms": round(float(word.end) * 1000, 1),
            })
    return {"text": "".join(text).strip(), "words": words}, info.language


def transcribe_pair(reference: np.ndarray, capture: np.ndarray,
                    rate: int, model: str) -> tuple[dict, dict]:
    """Decode both clips with the same model and reference-detected language.

    The caller selects a cache label, never an arbitrary path or Hub ID.
    """
    if rate != 16000:
        raise ValueError("离线识别需要 16 kHz 单声道音频")
    clips = [np.asarray(x, dtype=np.float32) for x in (reference, capture)]
    if any(x.ndim != 1 or not x.size or not np.isfinite(x).all() for x in clips):
        raise ValueError("离线识别需要两段有效的单声道音频")
    folder = _cached_models().get(model)
    if folder is None:
        raise ValueError("未找到完整的本地 Whisper 模型，请重新选择，或关闭离线识别")
    if not _busy.acquire(blocking=False):
        raise RuntimeError("已有离线转写任务，请等待完成")
    try:
        # Avoid importing this optional, relatively large stack at app startup.
        backend = importlib.import_module("faster_whisper")
        engine = backend.WhisperModel(
            str(folder), device="cpu", compute_type="int8", local_files_only=True,
            cpu_threads=min(os.cpu_count() or 1, 4),
        )
        first, language = _decode(engine, clips[0])
        second, _ = _decode(engine, clips[1], language)
        return first, second
    except (ImportError, OSError) as exc:
        raise RuntimeError("无法加载本地 faster-whisper，请检查识别依赖和模型文件") from exc
    except Exception as exc:
        raise RuntimeError(f"离线识别失败，请检查模型和输入音频（{exc}）") from exc
    finally:
        _busy.release()
