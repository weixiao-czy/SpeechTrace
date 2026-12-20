"""Offline audio comparison. All event coordinates are on the reference clock."""

import numpy as np


def _fft_size(length):
    return 1 << (int(length) - 1).bit_length()


def _seeds(reference, capture, rate):
    """Find candidate delays cheaply, including ones on either side of a cut."""
    step = max(1, rate // 2000)

    def downsample(samples):
        blocks = samples[:len(samples) // step * step].reshape(-1, step)
        return blocks.mean(axis=1) - samples.mean()

    x, y = downsample(reference), downsample(capture)
    size = _fft_size(len(x) + len(y) - 1)
    corr = np.fft.irfft(np.fft.rfft(y, size) * np.fft.rfft(x[::-1], size), size)
    peaks = np.abs(corr[:len(x) + len(y) - 1])
    radius = int(rate * 0.30 / step)
    lags = []
    threshold = .06 * peaks.max()
    for _ in range(5):
        i = int(peaks.argmax())
        if lags and peaks[i] < threshold:
            break
        lags.append((i - len(x) + 1) * step)
        peaks[max(0, i - radius):i + radius + 1] = 0
    # The local search cannot see another equally good copy a second away.
    # Verify candidate repetition periods on the original, undecimated samples.
    for lag in lags[1:]:
        period = abs(lag - lags[0])
        if 2 * period > len(reference) + step:
            continue
        index = np.linspace(0, len(reference) - period - step - 1, 2048, dtype=int)
        a = reference[index]
        b = reference[index + period + np.arange(-step, step + 1)[:, None]]
        error = np.mean((a - b) ** 2, axis=1)
        if error.min() < 0.001 * np.mean(a ** 2):
            return []
    return lags


def _match(template, capture, start, delay, radius, rate):
    """Local zero-mean normalized cross correlation, accepting inverted polarity."""
    n = len(template)
    lo = max(0, start + delay - radius)
    hi = min(len(capture), start + delay + radius + n)
    if hi - lo < n:
        return None
    audio = capture[lo:hi]
    size = _fft_size(len(audio))  # no circular overlap in the valid region
    spectrum = np.fft.rfft(audio, size) * np.fft.rfft(template, size).conj()
    corr = np.abs(np.fft.irfft(spectrum, size)[:len(audio) - n + 1])

    def sum_windows(a):
        prefix = np.empty(len(a) + 1)
        prefix[0] = 0
        np.cumsum(a, dtype=np.float64, out=prefix[1:])
        return prefix[n:] - prefix[:-n]

    power = sum_windows(audio * audio) - sum_windows(audio) ** 2 / n
    corr /= np.sqrt(np.maximum(power, n * 1e-10))
    i = int(corr.argmax())
    score = min(1., float(corr[i]))
    if score < 0.68:
        return None
    # A periodic test tone can score 1 at many delays. Reject such ties.
    radius = max(1, round(rate * .010))
    corr[max(0, i - radius):i + radius + 1] = 0
    if corr.max() > score - max(.015, (1 - score) * .10):
        return None
    return lo + i - start, score


def _track(x, y, rate):
    """Follow the last reliable lag; search alternate seeds after a loss of lock."""
    seeds = _seeds(x, y, rate)
    if not seeds:
        return np.empty((0, 3)), 0
    delay = seeds[0]
    search = round(rate * .35)
    window = min(round(rate * .20), min(len(x), len(y)) // 2)
    hop = max(1, round(window * .60))
    points = []
    active = 0
    floor = max(1e-5, .008 * float(x.std())) * np.sqrt(window)
    for start in range(0, len(x) - window + 1, hop):
        template = x[start:start + window]
        template = template - template.mean()
        norm = np.linalg.norm(template)
        if norm < floor:
            continue
        template /= norm
        active += 1
        gap = start + window // 2 - points[-1][0] if points else None
        locked = gap is not None and gap <= hop
        match = _match(template, y, start, delay, round(rate * .08) if locked else search, rate)
        if gap is not None and gap <= 2 * rate and (not match or match[1] < .85):
            # A quiet tail after a cut may be too weak to form a global peak.
            wider = _match(template, y, start, delay, round(rate * .88), rate)
            if wider and (not match or wider[1] > match[1]):
                match = wider
        if not match and active % 3 == 1:
            # Limit the cost on unrelated recordings.
            for seed in seeds:
                if abs(seed - delay) > search // 2:
                    match = _match(template, y, start, seed, search, rate)
                    if match:
                        break
        if match:
            delay, score = match
            points.append((start + window // 2, delay, score))
    data = np.asarray(points, dtype=float).reshape(-1, 3)
    # Reject lone false matches before looking for a persistent delay change.
    if len(data) > 1:
        near = np.abs(np.diff(data[:, 1])) <= np.maximum(.0006 * rate, .001 * np.diff(data[:, 0]))
        data = data[np.r_[near, False] | np.r_[False, near]]
    return data, active


def _trend(times, delays, rate):
    """Fit a common clock slope and separate intercepts across discontinuities."""
    jumps = np.abs(np.diff(delays)) >= np.maximum(.015 * rate, np.diff(times) * .004)
    group = np.r_[0, jumps.cumsum()]

    def means(values):
        return np.bincount(group, weights=values) / np.bincount(group)

    tx, dy = means(times), means(delays)
    dt = times - tx[group]
    spread = np.dot(dt, dt)
    enough = spread >= (rate * .75) ** 2
    slope = float(np.dot(dt, delays - dy[group]) / spread) if enough else 0.
    offsets = dy - slope * tx
    residual = delays - offsets[group] - times * slope
    jitter = float(np.sqrt(np.mean(residual ** 2))) if enough else None
    return offsets, slope, jitter, np.flatnonzero(jumps)


def _boundary(source, target, start, stop, before, after):
    """Find the split minimizing error under the old then the new delay.

    Work in the shorter timeline at the discontinuity. A deletion in the
    capture becomes an insertion in the reference when the inputs are swapped.
    """
    lo = max(int(start), -before, -after, 0)
    hi = min(int(stop), len(target) - before, len(target) - after, len(source))
    if hi <= lo:
        return lo
    segment = source[lo:hi]
    left, right = target[lo + before:hi + before], target[lo + after:hi + after]
    polarity = np.sign(np.dot(segment, left + right))
    gain = np.linalg.norm(left + right) / max(1e-8, np.linalg.norm(segment)) * .7071
    predicted = segment * (polarity * gain)
    delta = (left - predicted) ** 2 - (right - predicted) ** 2
    return lo + int(np.argmin(np.r_[0., np.cumsum(delta, dtype=float)]))


def _runs(mask, max_gap):
    hits = np.flatnonzero(mask)
    if len(hits):
        for run in np.split(hits, np.flatnonzero(np.diff(hits) > max_gap + 1) + 1):
            yield int(run[0]), int(run[-1] + 1), len(run)


def _levels(x, y, rate, boundaries, offsets, slope, missing, times, add):
    """Compare 10 ms frames, ignoring deleted regions and natural silence."""
    step = round(rate * .01)
    starts = np.arange(len(x) // step) * step
    centers = starts + step // 2
    idx = np.searchsorted(boundaries, centers, side="right")
    pos = starts + np.rint(offsets[idx] + slope * centers).astype(int)
    valid = (pos >= 0) & (pos + step <= len(y))
    for a, b in missing:
        valid &= (starts + step <= a) | (starts >= b)
    pos = pos.clip(0, len(y) - step)
    ref = np.sqrt(np.mean(x[:len(starts) * step].reshape(-1, step) ** 2, axis=1))
    power = np.r_[0., np.cumsum(y * y, dtype=float)]
    cap = np.sqrt((power[pos + step] - power[pos]) / step)
    active = valid & (ref > max(1e-5, .012 * np.percentile(ref, 95)))
    unexplained = active.copy()
    if active.any():
        ratios = cap[active] / ref[active]
        gain = max(1e-3, np.percentile(ratios, 65))
        quiet = active & (cap < ref * gain * .018)
        for a, b, count in _runs(quiet, 5):
            if count >= 3:
                unexplained[a:b] = False
                add("dropout", a * step, b * step, "error", "采集信号中断",
                    f"参考轨有声，采集电平相对预期下降超过 34 dB，涉及约 {count * 10} ms。",
                    "检查静音填充、降噪门限和语音活动检测，回听该段采集音频。")

    # Repeated near-rail samples, not a single legitimate full-scale peak.
    rail = np.abs(y) >= .999
    pairs = np.r_[0, np.cumsum(rail[1:] & rail[:-1], dtype=np.int32)]
    clipped = valid & (pairs[pos + step - 1] - pairs[pos] >= 2)
    for a, b, count in _runs(clipped, 12):
        if count >= 2:
            unexplained[a:b] = False
            add("clipping", a * step, b * step, "warning", "疑似削波",
                f"采集轨有 {count} 个 10 ms 窗口出现连续满幅样本。",
                "对照原始波形，检查采集增益、自动增益和整数转换时的限幅。")

    # A burst of different audio can leave energy and the final delay unchanged.
    lo = np.searchsorted(times, centers - .15 * rate)
    hi = np.searchsorted(times, centers + .15 * rate)
    for a, b, count in _runs(unexplained & (lo == hi), 3):
        if count >= 30:
            add("mismatch", a * step, b * step, "warning", "局部波形无法匹配",
                "该区间参考轨有声，但未找到稳定的局部对应点，区间边界为估计值。",
                "对照回听两轨，检查内容替换、混入杂音、变速或过强的信号处理。")


def analyze(reference: np.ndarray, capture: np.ndarray, rate: int = 16000) -> dict:
    """Compare normalized mono tracks at the same rate. Positive lag means late."""
    x, y = (np.asarray(a, dtype=np.float32) for a in (reference, capture))
    if not isinstance(rate, (int, np.integer)) or rate < 1000:
        raise ValueError("采样率必须为至少 1000 Hz 的整数。")
    if any(a.ndim != 1 or not len(a) or not np.isfinite(a).all() for a in (x, y)):
        raise ValueError("请提供两段非空、有限的单声道音频。")

    def ms(samples):
        return round(float(samples) * 1000 / rate, 2)

    events = []
    result = dict(offset_ms=None, confidence=0., drift_ppm=None, jitter_ms=None,
                  events=events, anchors=[])

    def add(kind, start, end, severity, title, detail, advice):
        events.append(dict(kind=kind, start_ms=ms(max(0, min(len(x), start))),
                           end_ms=ms(max(0, min(len(x), end))), severity=severity,
                           title=title, detail=detail, advice=advice))

    if min(len(x), len(y)) < .1 * rate or min(x.std(), y.std()) < 1e-5:
        add("low_confidence", 0, len(x), "warning", "无法可靠对齐",
            "至少一条音轨短于 100 ms 或接近静音。", "检查输入设备、声道及文件内容，选取有声片段重试。")
        return result

    points, active = _track(x, y, rate)
    coverage = len(points) / max(1, active)
    if len(points) < 2 or coverage < .12 * min(1, len(y) / len(x)):
        add("mismatch", 0, len(x), "warning", "未找到稳定的对应片段",
            "两条音轨可能内容不同、过于重复，或处理后波形差异较大。",
            "确认使用同一段素材，优先选取包含非重复语音的片段，并复核采样率。")
        return result

    times, delays, scores = points.T
    offsets, slope, jitter, jumps = _trend(times, delays, rate)
    result.update(offset_ms=ms(offsets[0]),
                  confidence=round(float(np.median(scores) * np.sqrt(coverage)), 3),
                  anchors=[dict(time_ms=ms(t), offset_ms=ms(d)) for t, d in zip(times, delays)])
    if jitter is not None:
        result.update(drift_ppm=round(slope * 1e6, 1), jitter_ms=ms(jitter))

    missing = []
    boundaries = []

    def loss(start, end, title):
        if end - start >= .015 * rate:
            missing.append((start, end))
            if np.max(np.abs(x[start:end]), initial=0.) < 1e-5:
                add("missing", start, end, "warning", "参考轨静音时长缩短",
                    f"静音段约缩短 {ms(end - start):g} ms，静音内的具体切点无法唯一确定。",
                    "检查是否主动裁剪了静音，不能据此判定语音丢失。")
                return
            add("missing", start, end, "error", title,
                f"按两轨对齐位置估算，约 {ms(end - start):g} ms 的参考内容未被覆盖。",
                "核对录制起止时刻、缓冲区读写和分段拼接处的样本计数。")

    loss(0, round(-offsets[0]), "采集开头缺失")
    for i in jumps:
        t1, t2 = times[i:i + 2]
        # A partially matching window can straddle the cut.
        t1 -= rate * .1
        t2 += rate * .1
        before, after = (int(v) for v in delays[i:i + 2])
        if after < before:
            cut = _boundary(y, x, t1 + before, t2 + after, -before, -after)
            start, end = cut - before, cut - after
            loss(start, end, "采集片段缺失")
            boundaries.append(end)
        else:
            cut = _boundary(x, y, t1, t2, before, after)
            boundaries.append(cut)
            add("inserted", cut, cut, "warning", "采集轨出现额外片段",
                f"从此处起采集相对延后约 {ms(after - before):g} ms。",
                "检查重复写入、缓冲暂停和额外静音填充。")
    loss(round((len(y) - offsets[-1]) / (1 + slope)), len(x), "采集结尾缺失")
    _levels(x, y, rate, boundaries, offsets, slope, missing, times, add)
    events.sort(key=lambda e: e["start_ms"])
    return result
