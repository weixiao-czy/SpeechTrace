# Recreate the synthetic test signal with the offline Windows voice.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice.SelectVoice("Microsoft Zira Desktop")
    $voice.Rate = 0
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,16,1)
    $voice.SetOutputToWaveFile("$PWD\speechtrace\web\demo.wav", $format)
    $voice.Speak("Welcome to the audio test. Today we will compare the original recording with the captured signal. Watch the waveform for any missing words. Listen carefully for distortion near the end of this sentence.")
} finally {
    $voice.Dispose()
}
