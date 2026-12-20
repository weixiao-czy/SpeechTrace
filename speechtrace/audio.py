"""Bounded in-memory decoding. Only normalized mono copies are used for analysis."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

RATE = 16000
LIMIT = 64 * 1024 * 1024
MAX_SECONDS = 300
FORMATS = {".wav", ".flac", ".mp3", ".ogg"}


@dataclass
class Track:
    name: str
    data: np.ndarray
    rate: int = RATE
    channels: int = 1

    def describe(self):
        return {
            "name": self.name, "sample_rate": self.rate, "channels": self.channels,
            "duration_ms": round(len(self.data) * 1000 / RATE, 2),
            "peak_dbfs": round(20 * np.log10(max(1e-6, float(np.max(np.abs(self.data))))), 2),
        }

    def envelope(self):
        # Keep display data independent of the original sample rate.
        step = max(1, (len(self.data) + 5999) // 6000)
        peaks = np.maximum.reduceat(np.abs(self.data), np.arange(0, len(self.data), step))
        return np.rint(255 * peaks.clip(0, 1)).astype("uint8").tolist()

    def wav(self):
        target = BytesIO()
        sf.write(target, self.data, RATE, format="WAV", subtype="PCM_16")
        return target.getvalue()


def decode(name: str, source) -> Track:
    name = Path(name.replace("\\", "/")).name
    if Path(name).suffix.lower() not in FORMATS:
        raise ValueError("仅支持 WAV、FLAC、MP3 或 OGG 音频。")
    source.seek(0, 2)
    if source.tell() > LIMIT:
        raise ValueError("单个文件不能超过 64 MB。")
    source.seek(0)
    try:
        with sf.SoundFile(source) as handle:
            rate, channels = handle.samplerate, handle.channels
            if not 4000 <= rate <= 192000 or channels > 8:
                raise ValueError("支持 4–192 kHz、最多 8 声道的音频。")
            if handle.frames > rate * MAX_SECONDS:
                raise ValueError("单段音频最长 5 分钟。")
            chunks = []
            for block in handle.blocks(blocksize=rate, dtype="float32", always_2d=True):
                if len(chunks) >= MAX_SECONDS:
                    raise ValueError("单段音频最长 5 分钟。")
                chunks.append(np.mean(block, axis=1))
    except (sf.SoundFileError, OSError, OverflowError) as exc:
        raise ValueError("音频无法解码，请检查文件是否完整，或转换为 PCM WAV。") from exc
    if not chunks:
        raise ValueError("音频为空。")
    mono = np.concatenate(chunks)
    if len(mono) < rate * 0.1 or not np.isfinite(mono).all():
        raise ValueError("请使用至少 100 ms 且采样值有效的音频。")
    if rate != RATE:
        mono = soxr.resample(mono, rate, RATE)
    return Track(name, mono, rate, channels)


def read_track(path: Path) -> Track:
    with path.open("rb") as stream:
        return decode(path.name, stream)
