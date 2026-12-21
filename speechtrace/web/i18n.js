"use strict";

// The Chinese source strings are also the display fallback for older reports.
// Translate only interface strings, never user labels, file names or transcripts.
const translations = new Map(Object.entries({
  "SpeechTrace · 音频对齐诊断": "SpeechTrace · Audio diagnostics",
  "诊断工作台": "Workbench",
  "历史报告": "History",
  "本地运行": "Running locally",
  "服务断开": "Disconnected",
  "MCP 接入": "MCP setup",
  "使用帮助": "Help",
  "音频对齐诊断": "Audio diagnostics",
  "模拟示例": "Demo",
  "正在加载本地音频…": "Loading local audio…",
  "导出报告": "Export",
  "可打印报告 · HTML": "Print report · HTML",
  "诊断数据 · JSON": "Report data · JSON",
  "新建诊断": "New test",
  "播放或暂停（空格）": "Play or pause (Space)",
  "播放": "Play",
  "暂停": "Pause",
  "试听音轨": "Playback track",
  "参考音频": "Reference",
  "采集音频": "Capture",
  "中间音频": "Stage",
  "播放倍速": "Playback speed",
  "偏移补偿": "Align tracks",
  "缩小": "Zoom out",
  "放大": "Zoom in",
  "显示全段": "Fit to view",
  "时间 / 秒": "Time / s",
  "异常事件": "Events",
  "转写对比": "Transcripts",
  "链路分析": "Stages",
  "按级别筛选": "Filter by severity",
  "全部级别": "All levels",
  "错误": "Error",
  "警告": "Warning",
  "提示": "Info",
  "关闭": "Close",
  "请求失败，请检查文件及本地服务。": "Request failed. Check your files and local server.",
  "该音轨在此处没有音频。": "There is no audio here on this track.",
  "起始偏移": "Offset",
  "正数表示采集晚于参考。偏移补偿仅平移起点。": "Positive values mean the capture starts late. Alignment shifts only the start.",
  "对齐置信度": "Confidence",
  "局部相关性与匹配覆盖率的综合评分，非统计概率。": "Score based on local correlation and match coverage. This is not a probability.",
  "时间抖动": "Jitter",
  "局部偏移去除趋势后的均方根误差。": "Root mean square error of the local offsets after removing the trend.",
  "时钟漂移": "Clock drift",
  "根据匹配点估计的相对时钟偏差。": "Relative clock drift estimated from matching points.",
  "此报告仅保存了波形摘要，无法回听。": "Only a waveform summary was saved. Playback is unavailable.",
  "回环采集包含 200 ms 前导静音，起始偏移不能直接作为硬件延迟。": "Loopback includes 200 ms of leading silence. The offset includes more than hardware latency.",
  "当前对比轨": "Selected track",
  "参考转写": "Reference transcript",
  "采集转写": "Capture transcript",
  "（空）": "(empty)",
  "本次未提供转写。新建诊断时可填写两侧文本。": "No transcripts supplied. Start a new test to add both texts.",
  "转写差异": "Transcript changes",
  "缺少": "Missing",
  "新增": "Added",
  "替换": "Replaced",
  "本地 Whisper": "Local Whisper",
  "small（预先转写）": "small (precomputed)",
  "手动提供的转写": "Manual transcripts",
  "按中文字、英文词比较，忽略标点和大小写。只比较首尾两轨。": "Compares Chinese characters and English words on the first and last tracks, ignoring case and punctuation.",
  "判读提示": "Interpretation",
  "模型可能补全缺失的声音，也可能漏识完整语音。请结合波形与试听核对。": "A recognizer can fill gaps or miss speech. Check the waveform and listen to both tracks.",
  "对比轨": "Track",
  "置信度": "Confidence",
  "异常": "Events",
  "各阶段均未检出异常": "No events detected at any stage",
  "仅有首尾两轨": "Only the endpoints are available",
  "点击对比轨查看它与参考音频的差异。所有音频统一为 16 kHz 单声道进行分析。": "Select a track to compare it with the reference. All tracks are analyzed in 16 kHz mono.",
  "缺少中间轨时无法确定问题出在采集、重采样还是分段。新建诊断时可按顺序添加。": "Add intermediate tracks in order to distinguish capture, resampling and segmentation issues.",
  "首次出现异常的位置可用于缩小排查范围。相邻阶段的设置与日志仍需核对。": "Start with the first affected stage. Check the settings and logs on either side of it.",
  "编号": "No.",
  "事件类型": "Event",
  "开始时间": "Start",
  "持续时间": "Duration",
  "级别": "Severity",
  "筛选后没有匹配的事件": "No events match this filter",
  "未检出明显异常": "No clear issues detected",
  "事件详情": "Event details",
  "试听片段": "Play clip",
  "排查建议": "What to check",
  "请切换事件级别查看其他结果。": "Choose another severity to see more results.",
  "当前轨道未发现明显的静音替换、片段缺失或削波。仍可结合转写和听感复核。": "No clear dropouts, missing segments or clipping. Listen again and check the transcripts.",
  "诊断名称": "Test name",
  "时间": "Date",
  "偏移": "Offset",
  "回环": "Loopback",
  "文件": "Files",
  "还没有历史报告。新建诊断后，结果会保存在本机。": "No reports yet. Run a test to save a report on this computer.",
  "查看模拟示例": "View demo",
  "版本对比": "Compare runs",
  "刷新报告": "Refresh",
  "存储位置": "Storage",
  "尚未找到使用相同参考音频的两份报告。请用同一个参考文件分别对两个版本做诊断，然后在这里比较。": "Run two tests with the same reference recording, then return here to compare them.",
  "仅列出参考音频一致的诊断，比较每次的最终采集轨。": "Runs must share a reference. This compares their final captures.",
  "待测版本": "Candidate run",
  "基线版本": "Baseline run",
  "指标": "Metric",
  "基线": "Baseline",
  "待测": "Candidate",
  "变化": "Change",
  "变化为待测值减去基线值，置信度变化以百分点计。": "Change is candidate minus baseline. Confidence changes are in percentage points.",
  "文件对比": "Compare files",
  "WASAPI 回环": "WASAPI loopback",
  "诊断名称（可选）": "Test name (optional)",
  "例如，降噪开启 · v1.2": "e.g. Noise suppression on · v1.2",
  "支持 WAV、FLAC、MP3 和 OGG。单个文件最长 5 分钟，最大 64 MB，总计最多 160 MB。": "WAV, FLAC, MP3 or OGG. Up to 5 minutes and 64 MB per file, 160 MB total.",
  "添加中间轨（可选，按处理顺序）": "Add intermediate tracks in order (optional)",
  "最多三条，例如重采样、缓冲和分段后分别导出的音频。": "Add up to three tracks, for example after resampling, buffering and segmentation.",
  "中间轨": "Stage",
  "播放设备": "Playback device",
  "我确认播放参考音频，并采集该设备此时的全部系统输出。请先暂停其他应用的声音，最长 120 秒。": "I agree to play the reference and record all system audio on this device for up to 120 seconds. Pause other audio first.",
  "转写对比（可选）": "Compare transcripts (optional)",
  "识别方式": "Transcription",
  "手动输入转写": "Enter text manually",
  "离线 Whisper": "Offline Whisper",
  "诊断报告、波形摘要和转写将保存在本机，可由 MCP 读取。": "Reports, waveform summaries and transcripts are saved locally and accessible through MCP.",
  "额外保存 16 kHz 单声道音频副本，供历史回听": "Save a 16 kHz mono copy for later playback",
  "取消": "Cancel",
  "开始诊断": "Run test",
  "播放并诊断": "Play and test",
  "正在查找输出设备…": "Looking for output devices…",
  "默认": "Default",
  "仅使用系统回环，不调用麦克风。": "System loopback only. The microphone stays off.",
  "未找到可用设备，请检查系统音频设置。": "No output devices found. Check your audio settings.",
  "正在回环测试…": "Recording loopback…",
  "正在分析…": "Analyzing…",
  "使用本机 stdio 服务，按需启动。请填入允许读取音频的本地目录，将下方片段加入 Codex 的 config.toml 或兼容客户端配置。": "Choose the folder the local stdio server may read. Add the snippet to Codex config.toml or a compatible MCP client. The server starts on demand.",
  "音频输入目录": "Audio input folder",
  "仅限制音频输入目录。客户端也可读取本机全部 SpeechTrace 报告，包括文件名和转写文本。请只接入可信客户端。": "The folder limits audio input only. Clients can read all local SpeechTrace reports, including filenames and transcripts. Connect trusted clients only.",
  "复制配置": "Copy configuration",
  "已复制": "Copied",
  "请手动复制上方配置": "Copy the configuration above manually",
  "准备同一段声音": "Start with the same material",
  "新建诊断，选择原始音频和同一内容的录制结果。也可以选择 WASAPI 回环，在本机播放并采集。不要使用纯音或长时间重复的音乐测试偏移。": "Start a new test with the original and a recording of it, or use WASAPI loopback to play and record locally. Avoid pure tones or repetitive music for alignment.",
  "对齐与回听": "Align and listen",
  "偏移为正表示采集晚于参考。偏移补偿只平移起点，保留局部错位。点击波形可跳转，空格键播放或暂停，耳机菜单切换音轨。异常时间以参考轨为准。": "A positive offset means the capture starts late. Alignment shifts the start while preserving local timing differences. Click the waveform to seek, press Space to play or pause, and use the headphones menu to switch tracks. Events use reference time.",
  "判断发生在哪一步": "Find the first affected stage",
  "可在文件对比中依次加入中间轨，在链路分析中切换。诊断只反映可观测的信号变化。报告中的抖动反映匹配点残差，不代表设备回调时间。": "Add intermediate files in order and switch between them in Stages. The report shows observable changes. Jitter measures residual timing error at matched points, not device callback timing.",
  "隐私和存储": "Privacy and storage",
  "默认仅保存诊断数据、波形摘要和转写，可勾选额外保存音频副本。原始文件保持不变。导出的报告不包含音频。": "By default only report data, waveform summaries and transcripts are saved. You can opt in to save audio copies. Original files stay unchanged. Exports contain no audio.",
  "打开模拟示例": "Open demo",
  "回环采集测试": "Loopback test",
  "WASAPI 回环采集": "WASAPI capture",
  "WASAPI 回环 · 含 200 ms 前导静音": "WASAPI loopback · includes 200 ms of leading silence",
  "MCP 文件对比": "MCP file comparison",
  "以参考时间为准，偏移为正表示采集较晚。抖动反映局部偏移的残差。内部处理的具体原因仍需结合应用日志核对。": "Times use the reference track. A positive offset means a late capture. Jitter reflects the residual local timing error. Check application logs to identify the cause.",
  "声道": "ch",
  "分析采样率": "Analysis rate",
  "抖动": "Jitter",
  "漂移": "Drift",
  "建议": "Suggested checks",
  "参考": "Reference",
  "采集": "Capture",
  "选择文件": "Choose file",
  "未选择文件": "No file selected",
  "语言偏好无法保存。": "Could not save the language preference.",

  // Diagnostic values from the local API, including reports saved by earlier releases.
  "离线识别需要 16 kHz 单声道音频": "Offline transcription requires 16 kHz mono audio.",
  "离线识别需要两段有效的单声道音频": "Offline transcription needs two valid mono tracks.",
  "未找到完整的本地 Whisper 模型，请重新选择，或关闭离线识别": "Local Whisper model incomplete. Choose another model or disable transcription.",
  "已有离线转写任务，请等待完成": "Wait for the current transcription to finish.",
  "无法加载本地 faster-whisper，请检查识别依赖和模型文件": "Could not load faster-whisper. Check dependencies and model files.",
  "仅支持 WAV、FLAC、MP3 或 OGG 音频。": "Choose a WAV, FLAC, MP3 or OGG file.",
  "单个文件不能超过 64 MB。": "Each file must be 64 MB or less.",
  "支持 4–192 kHz、最多 8 声道的音频。": "Use 4–192 kHz audio with up to 8 channels.",
  "单段音频最长 5 分钟。": "Each recording must be 5 minutes or shorter.",
  "音频无法解码，请检查文件是否完整，或转换为 PCM WAV。": "Could not decode audio. Check the file or convert it to PCM WAV.",
  "音频为空。": "The recording is empty.",
  "请使用至少 100 ms 且采样值有效的音频。": "Use at least 100 ms of audio with valid samples.",
  "找不到该输出设备对应的 WASAPI 回环端点，请重新选择设备": "No matching WASAPI loopback endpoint. Select another device.",
  "所选输出设备已不可用，请刷新设备列表": "The selected device is no longer available. Refresh the device list.",
  "打开回环设备超时，请检查设备状态": "Timed out opening the loopback device. Check its status.",
  "WASAPI 回环仅支持 Windows，请改用已录制的采集文件": "WASAPI requires Windows. Use an existing capture file.",
  "WASAPI 操作超时，已终止，请检查音频设备或驱动": "WASAPI timed out. Check the audio device and driver.",
  "音频进程意外退出，请检查 SoundCard 及设备驱动": "Audio process stopped unexpectedly. Check SoundCard and your device driver.",
  "回环采样率必须在 8000–192000 Hz 之间": "Loopback requires a sample rate of 8000–192000 Hz.",
  "回环需要有效的单声道参考音频": "Loopback requires a valid mono reference.",
  "回环测试最长 120 秒，请截取较短的参考片段": "Choose a shorter reference. Loopback is limited to 120 seconds.",
  "已有回环测试运行中，请等待完成": "Wait for the current loopback test to finish.",
  "采集信号中断": "Audio dropout",
  "检查静音填充、降噪门限和语音活动检测，回听该段采集音频。": "Listen to this passage. Check silence padding, noise gates and voice activity detection.",
  "疑似削波": "Possible clipping",
  "对照原始波形，检查采集增益、自动增益和整数转换时的限幅。": "Compare with the original waveform. Check input gain, automatic gain control and limiting during integer conversion.",
  "局部波形无法匹配": "Local mismatch",
  "该区间参考轨有声，但未找到稳定的局部对应点，区间边界为估计值。": "The reference contains audio here, but local matching was unstable. Boundaries are estimates.",
  "对照回听两轨，检查内容替换、混入杂音、变速或过强的信号处理。": "Listen for replaced content, noise, speed changes or heavy processing on either track.",
  "采样率必须为至少 1000 Hz 的整数。": "Use an integer sample rate of at least 1000 Hz.",
  "请提供两段非空、有限的单声道音频。": "Provide two nonempty mono tracks with finite samples.",
  "无法可靠对齐": "Low confidence",
  "至少一条音轨短于 100 ms 或接近静音。": "At least one track is shorter than 100 ms or nearly silent.",
  "检查输入设备、声道及文件内容，选取有声片段重试。": "Check the input device, channels and files. Try a passage with audible sound.",
  "未找到稳定的对应片段": "No stable match",
  "两条音轨可能内容不同、过于重复，或处理后波形差异较大。": "The tracks may differ in content, be too repetitive or have changed significantly during processing.",
  "确认使用同一段素材，优先选取包含非重复语音的片段，并复核采样率。": "Check the sample rates and choose the same passage of non-repetitive speech.",
  "参考轨静音时长缩短": "Shorter silence",
  "检查是否主动裁剪了静音，不能据此判定语音丢失。": "Check for intentional silence trimming. This alone does not show speech loss.",
  "核对录制起止时刻、缓冲区读写和分段拼接处的样本计数。": "Check recording boundaries, buffer reads and writes, and sample counts at segment joins.",
  "采集开头缺失": "Missing start",
  "采集片段缺失": "Missing audio",
  "采集轨出现额外片段": "Extra audio",
  "检查重复写入、缓冲暂停和额外静音填充。": "Check for duplicate writes, buffer stalls and added silence.",
  "采集结尾缺失": "Missing end",
  "请选择两份不同的报告。": "Select two different reports.",
  "参考音频不同或缺少音频指纹，请用同一份参考音频重新测试。": "References differ or lack fingerprints. Retest with the same reference.",
  "至少一份报告未可靠对齐，无法比较事件数、缺失时长和时间指标。": "At least one alignment is unreliable. Event counts, gap duration and timing cannot be compared.",
  "回环与文件测试的起点不同，偏移量不可直接比较。": "Loopback and file tests start at different times. Their offsets cannot be compared.",
  "回环偏移包含预留静音。": "Loopback offsets include leading silence.",
  "回环预留静音不同，偏移量不可比较。": "Loopback lead-ins differ. Offsets cannot be compared.",
  "缺失与中断": "Missing audio and dropouts",
  "时间偏移": "Offset",
  "至少一份报告缺少完整转写，无法比较漏字词。": "Missing words cannot be compared without complete transcripts.",
  "参考转写不同，漏字词数不可比较。": "Reference transcripts differ. Missing word counts cannot be compared.",
  "转写来源不同，漏字词变化也可能来自识别模型。": "Transcript sources differ. Recognition models may affect word counts.",
  "转写漏字词": "Missing words",
  "条": "count",
  "个": "count",
  "音轨编号无效。": "Invalid track number.",
  "缺少必要音频文件。": "Select the required audio files.",
  "请确认回环播放和采集范围。": "Confirm playback and recording of all output on the selected device.",
  "请选择诊断方式。": "Choose a test mode.",
  "请将所有文件的总大小控制在 160 MB 以内。": "Keep the total upload below 160 MB.",
  "已有任务在运行，请等待完成。": "Wait for the current test to finish.",
  "找不到该报告或音频，请刷新后重试。": "Report or audio not found. Refresh and try again.",
  "无法读取或存储报告，请检查目录权限及剩余空间。": "Could not read or save data. Check folder permissions and free disk space.",
  "每段文本最多 20000 个字符。": "Use up to 20,000 characters per transcript.",
  "每段转写最多 5000 个字词。": "Use up to 5,000 words or Chinese characters per transcript.",
  "请提供参考轨、采集轨和最多三条中间轨。": "Provide a reference, a capture and up to three intermediate tracks.",
  "报告编号无效。": "Invalid report ID.",
  "最多三条中间轨。": "Add up to three intermediate tracks."
}));

const preferred = document.documentElement.dataset.language;
let language = preferred === "auto" ? (/^zh\b/i.test(navigator.language) ? "zh-CN" : "en") : preferred;
const english = () => language === "en";
const T = text => english() ? translations.get(text) ?? text : text;

function channels(n) {
  if (english()) return n === 1 ? "Mono" : n === 2 ? "Stereo" : n + " ch";
  return (n === 1 ? "单" : n === 2 ? "双" : n) + "声道";
}

function trackName(report, name) {
  return report.source === "loopback" && name === "WASAPI 回环采集" ? T(name) : name;
}

// Match only known diagnostic templates. Values are measurements from the report.
const measurements = [
  [/^参考轨有声，采集电平相对预期下降超过 34 dB，涉及约 ([\d.]+) ms。$/, "The reference is audible, but the capture drops more than 34 dB below its expected level for about $1 ms."],
  [/^采集轨有 (\d+) 个 10 ms 窗口出现连续满幅样本。$/, "Consecutive full-scale samples appeared in $1 capture windows of 10 ms each."],
  [/^采集轨有 (\d+) 个 10 ms 窗口出现平顶，峰均比相对参考轨下降，可能曾经限幅。$/, "Flat peaks and a lower crest factor than the reference in $1 capture windows of 10 ms each suggest prior limiting."],
  [/^静音段约缩短 ([\d.]+) ms，静音内的具体切点无法唯一确定。$/, "Silence is about $1 ms shorter. The exact cut point is ambiguous."],
  [/^按两轨对齐位置估算，约 ([\d.]+) ms 的参考内容未被覆盖。$/, "About $1 ms of reference audio is missing from the aligned capture."],
  [/^从此处起采集相对延后约 ([\d.]+) ms。$/, "The capture is delayed by an additional $1 ms from this point."],
  [/^回环线程 COM 初始化失败 (.*)$/, "Loopback COM initialization failed $1"],
  [/^离线识别失败，请检查模型和输入音频（(.*)）$/s, "Offline transcription failed. Check the model and audio ($1)."],
  [/^缺少 SoundCard 或其运行依赖，无法使用 WASAPI（(.*)）$/s, "WASAPI needs SoundCard and its dependencies ($1)."],
  [/^WASAPI 操作失败，请检查输出设备及共享模式（(.*)）$/s, "WASAPI failed. Check device availability and shared mode ($1)."]
];
function diagnostic(text) {
  if (!english() || !text || translations.has(text)) return T(text);
  for (const [pattern, message] of measurements) {
    if (pattern.test(text)) return text.replace(pattern, message);
  }
  return text;
}

// Bind the original shell before any report, device or transcript is loaded.
function bindShell() {
  const bindings = [];
  const walker = document.createTreeWalker(document, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, value = node.data, key = value.trim();
    if (translations.has(key)) bindings.push(() => {
      if (node.isConnected) node.data = value.replace(key, T(key));
    });
  }
  for (const el of document.querySelectorAll("[aria-label],[title]")) {
    for (const attr of ["title", "aria-label"]) {
      const key = el.getAttribute(attr);
      if (key) bindings.push(() => el.setAttribute(attr, T(key)));
    }
  }
  return () => {
    document.documentElement.lang = language;
    for (const apply of bindings) apply();
    const button = document.getElementById("language");
    const label = button.querySelector("span");
    label.textContent = english() ? "中文" : "English";
    label.lang = english() ? "zh-CN" : "en";
    button.title = english() ? "切换到简体中文" : "Switch to English";
  };
}

// The native file input uses the browser locale. Keep it focusable and layer
// localized labels over it so file selection and keyboard access remain native.
function localizePickers(form) {
  for (const input of form.querySelectorAll('input[type="file"]')) {
    const box = document.createElement("span");
    box.className = "picker";
    const action = document.createElement("span"), filename = document.createElement("span");
    action.textContent = T("选择文件");
    filename.className = "ellipsis";
    input.before(box);
    box.append(input, action, filename);
    const update = () => {
      filename.textContent = input.files[0]?.name || T("未选择文件");
      filename.title = filename.textContent;
    };
    input.addEventListener("change", update);
    update();
  }
}
