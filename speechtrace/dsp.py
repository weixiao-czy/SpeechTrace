"""Offline audio comparison. All event coordinates are on the reference clock."""

import numpy as np

# Allow for sample rounding at each end of one 10 ms buffer.
MIN_STEP_SECONDS = .0095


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
            candidate, score = match
            # A lone vowel match during a gap must not move the next search
            # several seconds away. Keep searching from the last reliable lag
            # until the new lag is strong or corroborated by another window.
            if (score >= .85 or abs(candidate - delay) <= .001 * rate
                    or (points and abs(candidate - points[-1][1]) <= .001 * rate)):
                delay = candidate
            points.append((start + window // 2, candidate, score))
    data = np.asarray(points, dtype=float).reshape(-1, 3)
    # Reject lone false matches before looking for a persistent delay change.
    if len(data) > 1:
        near = np.abs(np.diff(data[:, 1])) <= np.maximum(.0006 * rate, .001 * np.diff(data[:, 0]))
        data = data[np.r_[near, False] | np.r_[False, near]]
    return data, active


def _trend(times, delays, rate):
    """Fit a common clock slope and separate intercepts across discontinuities."""
    jumps = np.abs(np.diff(delays)) >= np.maximum(MIN_STEP_SECONDS * rate, np.diff(times) * .004)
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


def _boundary(source, target, start, stop, before, after, rate):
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
    # Fit the gain only at the two verified anchors. Outside those windows
    # one candidate can contain a loud syllable absent from the other.
    width = min(len(segment), round(.20 * rate))
    actual = np.r_[left[:width], right[-width:]]
    known = np.r_[segment[:width], segment[-width:]]
    polarity = np.sign(np.dot(known, actual))
    gain = np.linalg.norm(actual) / max(1e-8, np.linalg.norm(known))
    predicted = segment * (polarity * gain)

    # Normalize by local energy so a fractional-sample error on a loud vowel
    # cannot outweigh a quiet consonant at the actual cut. Ignore the noise floor.
    floor = max(1e-12, .0001 * float(np.max(predicted ** 2)))

    def cost(signal):
        power = signal ** 2 + predicted ** 2
        radius = max(1, round(rate * .001))
        span = 2 * radius + 1
        energy = np.cumsum(np.pad(power, (radius + 1, radius)), dtype=float)
        return (signal - predicted) ** 2 / (energy[span:] - energy[:-span] + floor)

    delta = cost(left) - cost(right)
    # A repeated buffer can have many equivalent splits. Mark the start
    # of the second copy rather than an arbitrary point in the first.
    delta[left == right] = 0
    costs = np.r_[0., np.cumsum(delta, dtype=float)]
    return hi - int(np.argmin(costs[::-1]))


def _runs(mask, max_gap):
    hits = np.flatnonzero(mask)
    if len(hits):
        for run in np.split(hits, np.flatnonzero(np.diff(hits) > max_gap + 1) + 1):
            yield int(run[0]), int(run[-1] + 1), len(run)


def _short_gaps(x, y, rate, pos, active, gain):
    """Find a zero-filled buffer even if it straddles two analysis frames."""
    step = round(rate * .01)
    edges = np.flatnonzero(np.diff(np.r_[False, np.abs(y) < 1e-6, False]))
    lengths = edges[1::2] - edges[::2]
    gaps = edges.reshape(-1, 2)[(lengths >= .008 * rate) & (lengths < 4 * step)]
    if not len(gaps):
        return
    # Skip deleted regions and frames already explained by longer dropouts.
    frames = np.flatnonzero(active)
    if not len(frames):
        return
    mapped = pos[frames]
    indices = np.searchsorted(mapped, gaps[:, 0], side="right") - 1
    for (start, end), i in zip(gaps, indices):
        if i < 0 or start - mapped[i] >= step:
            continue
        a = int(frames[i] * step + start - mapped[i])
        b = int(a + end - start)
        if b > len(x) or not active[a // step:(b + step - 1) // step].all():
            continue
        if np.sqrt(np.mean(x[a:b] ** 2)) * gain > 1e-4:
            yield a, b


def _shape_checks(reference, capture, pos, ref, cap):
    """Check aligned frames in bounded batches, including sub-full-scale clipping."""
    step = reference.shape[1]
    windows = np.lib.stride_tricks.sliding_window_view(capture, step)
    limited = np.zeros(len(pos), dtype=bool)
    different = np.zeros(len(pos), dtype=bool)
    batch = max(1, 262144 // step)
    for i in range(0, len(pos), batch):
        s = slice(i, i + batch)
        a, b = reference[s], windows[pos[s]]
        peak = np.max(np.abs(b), axis=1)
        # A hard limit followed by attenuation or resampling leaves near-flat
        # peaks. Require a lower crest factor than the original as well, so
        # a gain change or an already flat reference alone is insufficient.
        near = np.abs(b[:, 1:]) >= .78 * peak[:, None]
        flat = near & (np.abs(np.diff(b, axis=1)) <= .012 * peak[:, None])
        limited[s] = ((peak > 1e-5) & (flat.sum(axis=1) >= max(3, .10 * step))
                      & (cap[s] * np.max(np.abs(a), axis=1) > 1.25 * ref[s] * peak))

        # Verify the waveform directly rather than inferring a mismatch from
        # the absence of a long-window anchor. Allow rounding in either direction.
        best = np.abs(np.mean(a * b, axis=1))
        for shift in (-1, 1):
            other = windows[(pos[s] + shift).clip(0, len(windows) - 1)]
            best = np.maximum(best, np.abs(np.mean(a * other, axis=1)))
        different[s] = best < .45 * ref[s] * cap[s]
    return limited, different


def _levels(x, y, rate, boundaries, offsets, slope, missing, add):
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
    frames = x[:len(starts) * step].reshape(-1, step)
    ref = np.sqrt(np.mean(frames ** 2, axis=1))
    power = np.r_[0., np.cumsum(y * y, dtype=float)]
    cap = np.sqrt((power[pos + step] - power[pos]) / step)
    active = valid & (ref > max(1e-5, .012 * np.percentile(ref, 95)))
    unexplained = active.copy()
    limited, different = _shape_checks(frames, y, pos, ref, cap)
    if active.any():
        def dropout(a, b, duration):
            unexplained[a // step:(b + step - 1) // step] = False
            add("dropout", a, b, "error", "采集信号中断",
                f"参考轨有声，采集电平相对预期下降超过 34 dB，涉及约 {duration} ms。",
                "检查静音填充、降噪门限和语音活动检测，回听该段采集音频。")

        ratios = cap[active] / ref[active]
        gain = max(1e-3, np.percentile(ratios, 65))
        quiet = active & (cap < ref * gain * .018)
        changed = different & active & ~quiet
        for a, b, count in _runs(quiet, 5):
            # A different syllable can end quietly. Keep a brief, non-silent
            # dip with that mismatch instead of splitting off a second alarm.
            if (b - a <= 5 and np.all(cap[a:b] > 1e-6)
                    and (changed[max(0, a-6):a].sum() >= 5 or changed[b:b+6].sum() >= 5)):
                continue
            if count >= 3:
                dropout(a * step, b * step, count * 10)
        for a, b in _short_gaps(x, y, rate, pos, unexplained, gain):
            dropout(a, b, round((b - a) * 1000 / rate))

    # Repeated near-rail samples, not a single legitimate full-scale peak.
    rail = np.abs(y) >= .999
    pairs = np.r_[0, np.cumsum(rail[1:] & rail[:-1], dtype=np.int32)]
    rail_hits = valid & (pairs[pos + step - 1] - pairs[pos] >= 2)
    for a, b, count in _runs(rail_hits | (unexplained & limited), 12):
        full = int(rail_hits[a:b].sum())
        if full >= 2 or count >= 4:
            unexplained[a:b] = False
            detail = (f"采集轨有 {full} 个 10 ms 窗口出现连续满幅样本。" if full >= 2 else
                      f"采集轨有 {count} 个 10 ms 窗口出现平顶，峰均比相对参考轨下降，可能曾经限幅。")
            add("clipping", a * step, b * step, "warning", "疑似削波",
                detail,
                "对照原始波形，检查采集增益、自动增益和整数转换时的限幅。")

    # A burst of different audio can leave energy and the final delay unchanged.
    for a, b, count in _runs(unexplained & different, 3):
        if count >= 5 and count >= .60 * (b - a):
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
        if end - start >= MIN_STEP_SECONDS * rate:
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
    for group, i in enumerate(jumps):
        t1, t2 = times[i:i + 2]
        # Individual anchors on high-frequency speech can pick the opposite
        # polarity two samples away. Use the fitted lags on either side.
        before = round(offsets[group] + slope * t1)
        after = round(offsets[group + 1] + slope * t2)
        # A partially matching window can straddle the cut.
        t1 -= rate * .1
        t2 += rate * .1
        if after < before:
            cut = _boundary(y, x, t1 + before, t2 + after, -before, -after, rate)
            start, end = cut - before, cut - after
            loss(start, end, "采集片段缺失")
            boundaries.append(end)
        else:
            cut = _boundary(x, y, t1, t2, before, after, rate)
            boundaries.append(cut)
            add("inserted", cut, cut, "warning", "采集轨出现额外片段",
                f"从此处起采集相对延后约 {ms(after - before):g} ms。",
                "检查重复写入、缓冲暂停和额外静音填充。")
    loss(round((len(y) - offsets[-1]) / (1 + slope)), len(x), "采集结尾缺失")
    _levels(x, y, rate, boundaries, offsets, slope, missing, add)
    events.sort(key=lambda e: e["start_ms"])
    return result
