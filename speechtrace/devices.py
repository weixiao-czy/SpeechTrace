"""Explicit, local Windows loopback tests. Importing this module opens no devices."""

import ctypes
import multiprocessing as mp
import sys
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Lock

import numpy as np

PRE_ROLL_MS = 200
POST_ROLL_MS = 400
MAX_SECONDS = 120
PEAK_LIMIT = 0.3
_busy = Lock()


def _outputs(sc):
    speakers = sc.all_speakers()
    if not speakers:
        return []
    try:
        default_id = sc.default_speaker().id
    except RuntimeError:
        default_id = None
    return [
        {"id": s.id, "name": s.name, "default": s.id == default_id}
        for s in speakers
    ]


def _record(sc, device_id, rate, frames, ready):
    # SoundCard initializes COM on the importing thread only. Open, use and
    # release the capture client on its own MTA thread.
    ole32 = ctypes.windll.ole32
    hr = ole32.CoInitializeEx(None, 0)
    try:
        if hr < 0:
            raise RuntimeError(f"回环线程 COM 初始化失败 (0x{hr & 0xffffffff:08x})")
        # get_microphone also accepts fuzzy matches. Never fall back to a
        # physical microphone, even if a device disappears between calls.
        monitor = next(
            (m for m in sc.all_microphones(include_loopback=True)
             if m.isloopback and m.id == device_id),
            None,
        )
        if monitor is None:
            raise RuntimeError("找不到该输出设备对应的 WASAPI 回环端点，请重新选择设备")
        # Read stereo and downmix ourselves. A mono WASAPI request can yield
        # incorrect samples on stereo endpoints.
        with monitor.recorder(samplerate=rate, channels=2, blocksize=rate // 10) as stream:
            ready.set_result(None)
            return stream.record(numframes=frames).mean(axis=1, dtype=np.float32)
    except Exception as exc:
        if not ready.done():
            ready.set_exception(exc)
        raise
    finally:
        if hr >= 0:
            ole32.CoUninitialize()


def _run_test(sc, audio, rate, device_id):
    if not device_id:
        device_id = sc.default_speaker().id
    speaker = next((s for s in sc.all_speakers() if s.id == device_id), None)
    if speaker is None:
        raise RuntimeError("所选输出设备已不可用，请刷新设备列表")

    peak = float(np.abs(audio).max())
    if peak > PEAK_LIMIT:
        audio = audio * (PEAK_LIMIT / peak)
    before = rate * PRE_ROLL_MS // 1000
    after = rate * POST_ROLL_MS // 1000
    frames = before + len(audio) + after
    # Keep feeding silent output through the recording tail. SoundCard's
    # play() returns when samples are queued, before the output buffer drains.
    block = rate // 10
    padded = np.pad(audio, (before, after + block))
    ready = Future()
    with speaker.player(samplerate=rate, channels=2, blocksize=block) as player:
        with ThreadPoolExecutor(max_workers=1) as pool:
            recording = pool.submit(_record, sc, device_id, rate, frames, ready)
            ready.result(timeout=5)
            player.play(padded)
            return recording.result(), rate


def _worker(pipe, audio, rate, device_id):
    with pipe:
        try:
            import soundcard as sc

            value = _outputs(sc) if audio is None else _run_test(sc, audio, rate, device_id)
        except ImportError as exc:
            pipe.send((False, f"缺少 SoundCard 或其运行依赖，无法使用 WASAPI（{exc}）"))
        except TimeoutError:
            pipe.send((False, "打开回环设备超时，请检查设备状态"))
        except Exception as exc:
            pipe.send((False, f"WASAPI 操作失败，请检查输出设备及共享模式（{exc or type(exc).__name__}）"))
        else:
            pipe.send((True, value))


def _isolated(timeout, audio=None, rate=None, device_id=None):
    # A hung driver cannot be interrupted by cancelling a Python thread.
    # The subprocess also keeps SoundCard's COM lifetime out of the UI.
    if sys.platform != "win32":
        raise RuntimeError("WASAPI 回环仅支持 Windows，请改用已录制的采集文件")
    ctx = mp.get_context("spawn")
    receive, send = ctx.Pipe(duplex=False)
    process = ctx.Process(target=_worker, args=(send, audio, rate, device_id), daemon=True)
    with receive, send:
        process.start()
        send.close()
        try:
            if not receive.poll(timeout):
                raise RuntimeError("WASAPI 操作超时，已终止，请检查音频设备或驱动")
            ok, result = receive.recv()
            if not ok:
                raise RuntimeError(result)
            return result
        except (EOFError, OSError) as exc:
            raise RuntimeError("音频进程意外退出，请检查 SoundCard 及设备驱动") from exc
        finally:
            process.join(0.5)
            if process.is_alive():
                process.terminate()
                process.join(2)
            process.close()


def outputs() -> list[dict]:
    """Enumerate output endpoints without opening any recording stream."""
    return _isolated(10)


def loopback(audio: np.ndarray, rate: int, device_id: str | None = None) -> tuple[np.ndarray, int]:
    """Play only on explicit request. Captures all audio mixed on this endpoint.

    The returned signal includes 200 ms of leading and 400 ms of trailing
    padding. Its alignment offset is not a hardware latency measurement.
    """
    audio = np.asarray(audio, dtype=np.float32)
    if not isinstance(rate, int) or not 8000 <= rate <= 192000:
        raise ValueError("回环采样率必须在 8000–192000 Hz 之间")
    if audio.ndim != 1 or not audio.size or not np.isfinite(audio).all():
        raise ValueError("回环需要有效的单声道参考音频")
    if audio.size > MAX_SECONDS * rate:
        raise ValueError(f"回环测试最长 {MAX_SECONDS} 秒，请截取较短的参考片段")
    if not _busy.acquire(blocking=False):
        raise RuntimeError("已有回环测试运行中，请等待完成")
    try:
        return _isolated(15 + audio.size / rate, audio, rate, device_id)
    finally:
        _busy.release()
