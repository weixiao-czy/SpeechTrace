<p align="center"><img src="docs/assets/header.svg" width="100%" alt="SpeechTrace · Windows 音频链路诊断"></p>

<p align="center"><a href="README.md">English</a> · <b>简体中文</b></p>

<h1 align="center">消失的三个词，丢在了哪一步？</h1>

<p align="center">对齐参考与采集音频，回听异常片段，检查转写差异。修复后，用同一段声音复测。</p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/releases/latest/download/SpeechTrace-Setup-x64.exe"><img src="docs/assets/download-zh.svg" alt="下载 SpeechTrace Windows x64 安装包（.exe）"></a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/releases/latest">版本说明与 SHA-256</a>　·　<a href="#快速启动">快速启动</a>　·　<a href="#先试一次">示例</a>　·　<a href="#mcp">MCP 工具</a>　·　<a href="#源码运行和验证">构建与测试</a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/raw/refs/heads/main/docs/SpeechTrace.mp4"><img src="docs/assets/preview.webp" width="864" alt="宣传片预览，展示如何定位 128 毫秒延迟和 1 秒静音中断。点击下载完整视频。"></a></p>

<p align="center"><a href="https://github.com/weixiao-czy/SpeechTrace/raw/refs/heads/main/docs/SpeechTrace.mp4"><b>▶ 英文界面实录 · 36 秒 · MP4</b></a>　·　<a href="https://github.com/weixiao-czy/SpeechTrace/blob/main/docs/SpeechTrace.en.srt">英文字幕</a></p>

## 快速启动

**Windows x64 安装包**　[下载 SpeechTrace-Setup-x64.exe](https://github.com/weixiao-czy/SpeechTrace/releases/latest/download/SpeechTrace-Setup-x64.exe)，选择空文件夹安装，然后运行 `SpeechTrace.exe`。无需另装 Python。安装包未签名，请对照[版本说明](https://github.com/weixiao-czy/SpeechTrace/releases/latest)核对 SHA-256。

<details>
<summary>从源码启动（Python 3.12 和 uv）</summary>

在 Windows x64 上准备 [uv](https://docs.astral.sh/uv/)，打开 PowerShell。

```powershell
git clone https://github.com/weixiao-czy/SpeechTrace.git
cd SpeechTrace
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\start-local.cmd
```

</details>

**切换语言**　点击右上角的 **中文** 或 **English** 即可切换，当前报告和播放位置会保留。首次启动时，中文浏览器默认使用简体中文，其他浏览器默认使用英文。应用会在本机记住你的选择。打印版 HTML 跟随界面语言，文件名、转写原文、JSON 和 MCP 数据保持不变。

启动后，工作台会重新分析[参考语音](examples/reference.wav)和[模拟采集轨](examples/loopback.wav)。转写里少了 **compare the original** 三个词。先听声音，再判断是哪一段出了问题。

![SpeechTrace 工作台中的模拟静音中断与削波](docs/assets/workbench-zh.png)

| 观测结果 | 如何验证 |
| --- | --- |
| **+128 ms** | 采集起点偏晚。开关偏移补偿，检查两条波形。 |
| **3.000–4.000 秒** | 参考轨有声，采集轨静音。点击事件 01 回听。 |
| **9.800–10.250 秒** | 多个窗口出现连续满幅样本。点击事件 02 检查疑似削波。 |

## 先试一次

1. 在安装目录或便携目录中双击 `SpeechTrace.exe`。两个 EXE 与 `_internal` 需要一起保留。安装器不覆盖已有目录内的文件，不改启动项。桌面快捷方式可选。
2. 启动时工作台展示模拟示例。点第一行的“采集信号中断”，用“试听片段”回听。耳机菜单可切换参考与采集轨。关闭“偏移补偿”可查看原始的起点差异。
3. 选择“新建诊断 → 文件对比”。支持 WAV、FLAC、MP3、OGG，单个文件 100 ms 至 5 分钟，最多 64 MiB、8 声道、4–192 kHz。工作台每次上传总上限 160 MiB，包含表单开销。
4. 如有中间文件，可按处理顺序加入最多三条，例如采集原始输出、重采样输出和分段拼接输出。打开“链路分析”切换对比对象。每条音轨分别与参考音频对齐。首个出错的观测点有助于缩小范围，不能仅凭最终录音断定驱动、缓冲区或 VAD 出错。
5. 要复测新版本，用同一个参考文件做两次诊断并分别命名，进入“历史报告 → 版本对比”。同一参考音频按归一到 16 kHz 单声道的采样内容校验。比较最终轨的异常数、缺失与中断时长、偏移、置信度、抖动和转写漏字词数。

## 实时回环

“新建诊断 → WASAPI 回环”会列出可用的播放设备。选择最长 120 秒的参考音频和设备，确认后才会播放并采集。回环会读到目标设备的全部混音，包括其他应用的声音。请暂停其他音源，确认虚拟声卡没有把测试音频路由至正在进行的通话。不会开启麦克风或修改系统音量。

回环使用 16 kHz 双声道播放与录制，分析时取均值。峰值上限 0.3，采集保留约 200 ms 前导和 400 ms 末尾余量。起始偏移包含前导及调度时间，不能直接作为硬件延迟。设备驱动、静音状态、音效和独占模式均可能影响结果。若不支持回环，可在目标软件导出录音，再用文件对比。

## 如何读报告

- 时间以参考轨为准。正偏移表示采集较晚。偏移补偿只平移起始位置，保留后续局部错位。
- 原采样率和声道数来自解码器。分析副本按声道均值下混，用 soxr 重采样到 16 kHz。反相声道可能抵消，重采样可能改变接近满幅的峰值。波形图显示压缩后的峰值包络。
- 算法用全局相关候选、局部归一化互相关与分段线性拟合跟踪偏移。置信度综合匹配覆盖率和相关度。抖动是匹配点偏移去趋势后的均方根误差，漂移用 ppm 表示。纯音、重复内容、强降噪、时间伸缩和弱相关信号可能无法对齐。
- 电平检测需要至少 3 个异常的 10 ms 有声窗，另行检查清晰语音中短至 8 ms 的近零填充。时间跳变阈值约 10 ms，还需两侧足够的可靠匹配点。完全重复的片段可能有多个等价切点。
- 局部波形不匹配需要至少 5 个异常窗。噪声或更短的故障可能导致漏报。降音量后的平顶波形及峰均比下降也会提示疑似削波，请结合原声复核。
- 转写对比按中文字、英文词做序列差异，忽略标点和大小写。手工文本没有词级时间戳。模型可能把缺失的声音补成文字，需核对波形。结果不作为标准 WER。
- HTML 报告可离线打开、打印，JSON 包含各阶段的锚点和事件。两者不含可回放的音频。

内置的英文语音由 Windows 离线合成。采集轨人工加入 128 ms 延迟，在参考时间 3.000–4.000 秒置零，在 9.800–10.300 秒放大并限幅。检测出的连续满幅窗口覆盖 9.800–10.250 秒。转写是本机 faster-whisper small 对此合成样本的预先识别结果。示例每次启动重新分析，未使用实机录音。源代码中的 `examples` 和便携目录中的 `_internal/examples` 包含可单独导入的音频对。

## 本地存储和权限

桌面程序仅在 127.0.0.1 的随机端口提供本地界面，优先打开 Edge 应用窗口，缺少 Edge 时使用默认浏览器。关闭页面后服务在失去心跳约 100 秒后退出，正在运行的诊断结束后才开始计时。默认保存报告、文件名、转写和波形摘要到 `%LOCALAPPDATA%\SpeechTrace\reports`。只有在工作台中明确勾选时才额外保留 16 kHz 单声道 WAV。没有勾选时，只在当前活动任务保留可回听数据。输入源文件不被修改。

MCP 与工作台默认共享报告。允许 MCP 客户端读取报告，意味着客户端可得到其中的文件名与转写。按需给两个进程设置独立的 `SPEECHTRACE_HOME` 环境变量隔离存储。MCP 不提供录音、播放或原始音频下载工具。

## MCP

工作台右上角“MCP 接入”提供可复制的 Codex TOML 和 MCP JSON，默认限定到示例目录。按需改为自己的音频目录。安装或搬动目录后请重新复制，避免使用旧路径。配置由用户添加，程序不会自行修改客户端设置。

```toml
[mcp_servers.speechtrace]
command = 'D:\Programs\SpeechTrace\SpeechTrace-MCP.exe'
args = ['--root', 'D:\Programs\SpeechTrace\_internal\examples']
```

直接启动 MCP 时，未指定 `--root` 则使用调用方工作目录下的 `input`。仅接受根目录内的本地普通音频文件，拒绝上级跳转、UNC 和符号链接。此参数只约束音频输入。桌面应用可以关闭，MCP 由客户端按需拉起。

| 工具 | 用途 |
| --- | --- |
| `run_audio_test` | 输入 reference_path 与 capture_path，可选 intermediate_paths、label、reference_text 和 capture_text，生成并保存报告 |
| `compare_transcripts` | 比较传入的 reference_text 与 capture_text，不保存 |
| `inspect_audio_gaps` | 按 report_id 获取各轨的中断、缺失、插入及对齐告警 |
| `analyze_latency` | 按 report_id 读取各轨的偏移、抖动、漂移和锚点 |
| `get_diagnostic_report` | 按 report_id 获取完整报告 |
| `list_reports` | 列出报告摘要和编号 |
| `compare_reports` | 用 baseline_id 与 candidate_id 比较同一参考音频的两次诊断 |

示例目录的首个测试可以给客户端这条指令。

> 调用 SpeechTrace 的 run_audio_test，参考文件用 reference.wav，采集文件用 loopback.wav。然后用 inspect_audio_gaps 和 analyze_latency 解释发生了什么。把观测与原因推测分开。

## 源码运行和验证

**可选的 Windows 实机回环测试**　安装项目依赖后，先用 `python -m tests.test_loopback` 列出设备。暂停其他音源，再运行 `python -m tests.test_loopback --device "完整输出设备名" --confirm`。脚本会低音量播放两段语音，在内存中分析所选设备的全部 WASAPI 混音。第一轮要求没有异常，第二轮将**播放前注入**的五种故障与原始语音对比，边界容差为 20 ms。测试覆盖 Windows 输出链路，无法衡量扬声器和麦克风之间的模拟信号。

在项目根目录运行，使用 Python 3.12 x64 和 PowerShell 7。

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.venv\Scripts\python.exe ui_entry.py
.venv\Scripts\python.exe mcp_entry.py --root examples
```

首次配置后可双击 `start-local.cmd`。源码版在环境有 faster-whisper 且本机有完整 Systran 模型缓存时，会在“转写对比”中提供离线识别选项。使用 CPU int8 和词级时间戳，不联网下载。实测环境为 faster-whisper 1.0.3。便携 EXE 和安装包不含识别运行库与模型，支持手动提供转写。

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
.\scripts\build.ps1
$env:SPEECHTRACE_MCP_EXE = (Resolve-Path output\SpeechTrace\SpeechTrace-MCP.exe).Path
.venv\Scripts\python.exe -m unittest discover -s tests -p test_mcp.py -v
.venv\Scripts\python.exe scripts\ui_test.py output\SpeechTrace\SpeechTrace.exe
.\scripts\installer.ps1
```

工作台测试需要 Edge，在临时工作目录用静音浏览器检查示例、播放进度、异常定位、输入错误、历史、版本对比和导出。不会触发真实的回环播放或录音。安装器生成脚本使用 Windows .NET Framework 的 C# 编译器，自动校验归档。已有同名安装包时，使用 `-Destination` 指定新的文件名。
