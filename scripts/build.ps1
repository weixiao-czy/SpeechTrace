param(
    [string] $DistPath = 'output',
    [string] $Python = '.venv\Scripts\python.exe'
)

$ErrorActionPreference = 'Stop'
$project = (Get-Item -LiteralPath (Join-Path $PSScriptRoot '..')).FullName
Push-Location -LiteralPath $project
try {
    $dist = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($DistPath)
    $target = Join-Path $dist 'SpeechTrace'
    $temporary = Join-Path $project 'temp'
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
    $staging = Join-Path $temporary "stage-$stamp"
    $backup = Join-Path $temporary "previous-$stamp"
    $package = Join-Path $staging 'SpeechTrace'
    $required = 'SpeechTrace.exe', 'SpeechTrace-MCP.exe', '_internal\speechtrace\web\demo.wav'

    # Build into a fresh directory. PyInstaller keeps its analysis and compiled
    # launchers in temp\build, and never receives a populated output directory.
    foreach ($destination in @($target, $temporary)) {
        if (-not $destination.StartsWith("$project\", [StringComparison]::OrdinalIgnoreCase)) {
            throw "Choose a destination inside $project"
        }
        for ($p = $destination; $p -ne $project; $p = Split-Path -Parent $p) {
            if ((Test-Path -LiteralPath $p) -and
                ((Get-Item -LiteralPath $p).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Cannot build through a symbolic link or junction: $p"
            }
        }
    }
    if (Test-Path -LiteralPath $target) {
        foreach ($file in $required) {
            if (-not (Test-Path -LiteralPath (Join-Path $target $file) -PathType Leaf)) {
                throw "Unrecognized existing directory. Set -DistPath to a fresh location: $target"
            }
        }
    }

    $cache = $env:PYINSTALLER_CONFIG_DIR
    try {
        $env:PYINSTALLER_CONFIG_DIR = Join-Path $temporary 'pyinstaller-cache'
        & $Python -m PyInstaller --workpath (Join-Path $temporary 'build') --distpath $staging SpeechTrace.spec
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed ($LASTEXITCODE)" }
    } finally {
        $env:PYINSTALLER_CONFIG_DIR = $cache
    }
    foreach ($file in $required) {
        if (-not (Test-Path -LiteralPath (Join-Path $package $file) -PathType Leaf)) {
            throw "Build output missing: $file"
        }
    }
    [IO.Directory]::CreateDirectory($dist) | Out-Null
    if (Test-Path -LiteralPath $target) {
        Move-Item -LiteralPath $target -Destination $backup
        Write-Host "Previous build retained in $backup"
    }
    try {
        Move-Item -LiteralPath $package -Destination $target
    } catch {
        if ((Test-Path -LiteralPath $backup) -and -not (Test-Path -LiteralPath $target)) {
            Move-Item -LiteralPath $backup -Destination $target
        }
        throw
    }
    & $Python scripts\package_support.py $target
    if ($LASTEXITCODE -ne 0) { throw "Could not stage build support files" }
    Write-Host "Built $target"
} finally {
    Pop-Location
}
