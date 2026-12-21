<p align="center"><img src="docs/assets/header.svg" width="100%" alt="SpeechTrace · Audio diagnostics for Windows and MCP"></p>

<p align="center"><b>English</b> · <a href="README.zh-CN.md">简体中文</a></p>

<h1 align="center">Where did those words go?</h1>

<p align="center">Line up a reference recording with the captured signal. Hear the gap, inspect the transcript,<br>and rerun the same test after a fix.</p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/releases/latest/download/SpeechTrace-Setup-x64.exe"><img src="docs/assets/download.svg" alt="Download SpeechTrace for Windows x64 (.exe)"></a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/releases/latest">Release notes &amp; SHA-256</a>　·　<a href="#quick-start">Quick start</a>　·　<a href="#try-the-demo">Demo</a>　·　<a href="#mcp">MCP tools</a>　·　<a href="#build-and-test">Build &amp; test</a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/raw/refs/heads/main/docs/SpeechTrace.mp4"><img src="docs/assets/preview.webp" width="864" alt="SpeechTrace demo preview showing 128 ms of delay and a one-second dropout. Download the full video."></a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/raw/refs/heads/main/docs/SpeechTrace.mp4"><b>▶ English walkthrough · 36 seconds · MP4</b></a>　·　<a href="https://github.com/weixiao-czy/SpeechTrace/blob/main/docs/SpeechTrace.en.srt">English captions</a></p>

## Try the demo

The original says “Today we will **compare the original** recording.” Those three words disappear from the captured transcript. What happened upstream?

![SpeechTrace workbench highlighting a one-second dropout and a clipped passage in synthetic speech](docs/assets/workbench.png)

| Observation | Evidence from the included synthetic pair |
| --- | --- |
| **+128 ms** | Capture starts late. Toggle offset compensation to line up the tracks. |
| **3.000–4.000 s** | The reference has speech while the capture drops to silence. Click event 01 to replay it. |
| **9.800–10.250 s** | Repeated full-scale samples indicate possible clipping. Click event 02 to inspect it. |

The app analyzes the [reference](examples/reference.wav) and [simulated capture](examples/loopback.wav) locally. The demo includes precomputed Whisper small transcripts. The two tracks can establish *when* the signal changed. To narrow down *where*, export intermediate audio from your pipeline and add up to three stages in processing order.

## Quick start

**Windows x64 installer.** [Download SpeechTrace-Setup-x64.exe](https://github.com/weixiao-czy/SpeechTrace/releases/latest/download/SpeechTrace-Setup-x64.exe), choose an empty folder and launch `SpeechTrace.exe`. No separate Python installation is required. The installer is unsigned. Check its SHA-256 against the [release notes](https://github.com/weixiao-czy/SpeechTrace/releases/latest).

<details>
<summary>Run from source with Python 3.12 and uv</summary>

On Windows x64, install [uv](https://docs.astral.sh/uv/) and run these commands in PowerShell.

```powershell
git clone https://github.com/weixiao-czy/SpeechTrace.git
cd SpeechTrace
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\start-local.cmd
```

</details>

**Language.** Click **English** or **中文** in the top bar to switch without losing your place. On first launch, SpeechTrace uses Simplified Chinese for Chinese browser locales and English otherwise. It remembers your choice on this computer. Printable HTML follows the current language. File names, transcripts, JSON and MCP data stay unchanged.

The desktop UI opens in an Edge app window or your default browser. The server listens on a random port on `127.0.0.1` and exits about 100 seconds after the last heartbeat.

| Control | Action |
| --- | --- |
| New test → Compare files | Compare two files, optionally adding three intermediate tracks and transcripts. |
| New test → WASAPI loopback | Choose a Windows playback endpoint and explicitly confirm playback and capture. |
| Play clip · Align tracks | Replay the selected event or toggle start-offset compensation. |
| Transcripts · Stages | Inspect changed words or compare each stage against the reference. |
| History → Compare runs | Compare two named runs using identical normalized reference samples. |
| Export | Save a printable HTML report or JSON with individual alignment anchors. |

**Input limits.** WAV, FLAC, MP3 or OGG. Each file can be 100 ms to 5 minutes, at most 64 MiB, 4–192 kHz and up to eight channels. The desktop request limit is 160 MiB including multipart overhead.

**Live loopback.** Use a reference of up to 120 seconds. The chosen device's entire output mix is captured. Pause other sources and check virtual cable routing before testing. SpeechTrace leaves the microphone and system volume alone. Playback peak is capped at 0.3. The offset includes a 200 ms lead-in and scheduling time. Allow 400 ms of trailing audio. Use the result for alignment, not a measurement of hardware latency.

## MCP

Open **MCP setup** for a ready-to-copy Codex TOML or MCP JSON snippet. The stdio server runs independently of the UI. To test the source checkout directly, point your client at the project's Python executable and `mcp_entry.py` with absolute paths.

```toml
[mcp_servers.speechtrace]
command = 'D:\dev\SpeechTrace\.venv\Scripts\python.exe'
args = ['D:\dev\SpeechTrace\mcp_entry.py', '--root', 'D:\dev\SpeechTrace\examples']
```

> Run `run_audio_test` with `reference.wav` and `loopback.wav`. Use `inspect_audio_gaps` and `analyze_latency` to explain the difference. Separate observed signal changes from possible causes.

| Tool | Result |
| --- | --- |
| `run_audio_test` | Save a report for `reference_path` and `capture_path`. Optionally add `intermediate_paths`, `label`, `reference_text` and `capture_text`. |
| `compare_transcripts` | Diff supplied texts without saving them. |
| `inspect_audio_gaps` | Return missing, muted or inserted sections and alignment warnings by `report_id`. |
| `analyze_latency` | Read offset, drift, jitter and anchors for each stage by `report_id`. |
| `get_diagnostic_report` | Fetch the complete report by `report_id`. |
| `list_reports` | Browse report summaries and IDs. |
| `compare_reports` | Compare `baseline_id` and `candidate_id` against one reference. |

### Data boundaries

`--root` restricts audio inputs to local files and defaults to `input` in the working directory. Parent traversal, UNC paths and links are rejected. MCP cannot trigger recording or playback. **MCP can read all reports in the shared store**, including filenames and transcripts. Only connect trusted clients. Set a separate `SPEECHTRACE_HOME` per process to isolate reports.

Reports and waveform summaries stay in `%LOCALAPPDATA%\SpeechTrace\reports` by default. Original files are left intact. The UI keeps playback audio for the active job and only saves normalized WAV copies when explicitly requested. HTML and JSON exports contain no playable audio.

<details>
<summary><b>How to interpret the measurements</b></summary>

- Analysis downmixes channels by averaging and resamples to 16 kHz with soxr. Inverted stereo channels can cancel. Resampling may change peak values. Displayed waveforms use peak envelopes.
- Global correlation seeds a local normalized cross-correlation search. A piecewise linear fit estimates drift in ppm and residual jitter in milliseconds. Confidence combines correlation and coverage. Repetition, noise and time stretching can make alignment ambiguous.
- The reference defines the clock. Positive offset means capture is late. Compensation shifts the start only. A delay jump needs roughly 10 ms and stable matches on both sides. Exact repeats can have several equivalent boundaries.
- The level detector looks for three affected 10 ms speech frames. A separate check catches near-zero buffers as short as 8 ms in clear speech. Local mismatches require at least five affected frames. Shorter or noisy events may be missed. Flat peaks and reduced crest factor can suggest clipping even after attenuation. Review warnings against the original audio.
- A transcript diff counts Chinese characters and English words, ignoring case and punctuation. It does not calculate standardized WER. The source UI offers offline ASR if faster-whisper and complete Systran models are already available locally. Tested with faster-whisper 1.0.3 on CPU int8. Packaged executables accept manual transcripts and omit model dependencies.

</details>

## Build and test

**Optional Windows hardware check.** After installing the project dependencies, run `python -m tests.test_loopback` to list outputs. Pause other audio, then run `python -m tests.test_loopback --device "Exact output name" --confirm`. This plays two quiet speech clips and analyzes the entire selected WASAPI mix in memory. The first pass expects no events. The second checks five faults added **before playback** against the original speech (±20 ms). This tests the Windows output path. It does not measure the analog signal at the speaker or microphone.

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.\scripts\build.ps1
.venv\Scripts\python.exe scripts\release_test.py
.venv\Scripts\python.exe scripts\ui_test.py output\SpeechTrace\SpeechTrace.exe
.\scripts\installer.ps1
```

Use PowerShell 7 and Windows .NET Framework 4.8 for packaging. Keep both executables and `_internal` together in `output\SpeechTrace`. The installer requires an empty destination. It creates a desktop shortcut only on request. The muted Edge acceptance test runs against synthetic audio, without starting live loopback.
