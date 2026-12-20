"""Comparable final-track metrics for two runs on the same reference signal."""


def _gap_ms(events):
    intervals = sorted(
        (e["start_ms"], e["end_ms"]) for e in events
        if e["kind"] in {"missing", "dropout"}
    )
    total = end = 0
    for left, right in intervals:
        total += max(0, right - max(left, end))
        end = max(end, right)
    return round(total, 3)


def compare(baseline: dict, candidate: dict) -> dict:
    """Deltas are candidate minus baseline. None means unavailable or incomparable."""
    if not baseline.get("id") or not candidate.get("id") or baseline["id"] == candidate["id"]:
        raise ValueError("请选择两份不同的报告。")
    key = baseline.get("reference_key")
    if not key or key != candidate.get("reference_key"):
        raise ValueError("参考音频不同或缺少音频指纹，请用同一份参考音频重新测试。")

    reports = (baseline, candidate)
    metrics, notes = [], []

    def add(key, label, unit, values, comparable=True):
        before, after = values
        delta = None
        if comparable and before is not None and after is not None:
            delta = round(after - before, 3)
        metrics.append(dict(key=key, label=label, unit=unit, before=before, after=after, delta=delta))

    matched = [
        r["alignment"].get("offset_ms") is not None and
        not any(e["kind"] in {"low_confidence", "mismatch"} for e in r["events"])
        for r in reports
    ]
    if not all(matched):
        notes.append("至少一份报告未可靠对齐，无法比较事件数、缺失时长和时间指标。")
    loopback = [r["source"] == "loopback" for r in reports]
    comparable_offset = loopback[0] == loopback[1]
    if not comparable_offset:
        notes.append("回环与文件测试的起点不同，偏移量不可直接比较。")
    elif all(loopback):
        comparable_offset = baseline["lead_in_ms"] == candidate["lead_in_ms"]
        notes.append("回环偏移包含预留静音。" if comparable_offset else "回环预留静音不同，偏移量不可比较。")

    def aligned(getter):
        return [getter(r) if ok else None for r, ok in zip(reports, matched)]

    add("events", "异常事件", "条", aligned(lambda r: len(r["events"])))
    add("gap_ms", "缺失与中断", "ms", aligned(lambda r: _gap_ms(r["events"])))
    add("offset_ms", "时间偏移", "ms", aligned(lambda r: r["alignment"]["offset_ms"]), comparable_offset)
    add("confidence", "对齐置信度", "%", [round(r["alignment"]["confidence"] * 100, 2) for r in reports])
    add("jitter_ms", "抖动", "ms", aligned(lambda r: r["alignment"].get("jitter_ms")))

    texts = [r.get("transcript") or {} for r in reports]
    missing = [t.get("missing") if t.get("reference", "").strip() and t.get("capture", "").strip()
               else None for t in texts]
    same_text = texts[0].get("reference") == texts[1].get("reference")
    if None in missing:
        notes.append("至少一份报告缺少完整转写，无法比较漏字词。")
    elif not same_text:
        notes.append("参考转写不同，漏字词数不可比较。")
    elif texts[0].get("model") != texts[1].get("model"):
        notes.append("转写来源不同，漏字词变化也可能来自识别模型。")
    add("missing_words", "转写漏字词", "个", missing, same_text)
    return {"baseline": baseline["id"], "candidate": candidate["id"], "metrics": metrics, "notes": notes}
