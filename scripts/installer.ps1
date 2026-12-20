param(
    [string] $SourceDir = (Join-Path $PSScriptRoot '..\output\SpeechTrace'),
    [string] $Destination = (Join-Path $PSScriptRoot '..\output\SpeechTrace-Setup.exe')
)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$source = (Resolve-Path -LiteralPath $SourceDir).ProviderPath
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination)
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw 'Windows x64 with .NET Framework 4.8 is required for packaging.'
}
if ((Test-Path -LiteralPath $target) -or [IO.Path]::GetExtension($target) -ne '.exe') {
    throw "Choose an unused .exe destination: $target"
}
foreach ($name in 'SpeechTrace.exe', 'SpeechTrace-MCP.exe') {
    $file = Get-Item -LiteralPath (Join-Path $source $name)
    if ($file.PSIsContainer -or $file.Length -eq 0) { throw "Missing application file: $name" }
}
if (-not (Test-Path -LiteralPath (Join-Path $source '_internal') -PathType Container)) {
    throw 'The source directory must include _internal.'
}
if (Get-ChildItem -Force -Recurse -LiteralPath $source -Attributes ReparsePoint) {
    throw 'The installer source must not contain links or junctions.'
}

$work = Join-Path $PSScriptRoot ('..\temp\setup-' + [guid]::NewGuid().ToString('N'))
$work = [IO.Directory]::CreateDirectory($work).FullName
$zip = Join-Path $work 'payload.zip'
$digest = Join-Path $work 'payload.sha256'
$candidate = Join-Path $work 'SpeechTrace-Setup.exe'
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory(
    $source, $zip, [IO.Compression.CompressionLevel]::Optimal, $false, [Text.Encoding]::UTF8
)
[IO.File]::WriteAllText($digest, (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash)

$options = @(
    '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001',
    '/reference:System.IO.Compression.dll', '/reference:System.Windows.Forms.dll',
    '/reference:System.Drawing.dll', '/reference:Microsoft.CSharp.dll',
    "/resource:$zip,SpeechTrace.Payload", "/resource:$digest,SpeechTrace.Digest",
    "/out:$candidate", (Join-Path $PSScriptRoot 'Setup.cs')
)
$icon = Join-Path $PSScriptRoot 'app.ico'
if (Test-Path -LiteralPath $icon -PathType Leaf) { $options += "/win32icon:$icon" }
& $compiler @options
if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed.' }
$check = Start-Process -FilePath $candidate -ArgumentList '--verify' -PassThru -Wait -WindowStyle Hidden
if ($check.ExitCode -ne 0) { throw 'Payload integrity or archive validation failed.' }
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
[IO.File]::Copy($candidate, $target, $false)
Get-Item -LiteralPath $target | Select-Object FullName, Length
