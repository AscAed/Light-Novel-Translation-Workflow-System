$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$toolRoot = Join-Path $projectRoot '.codex\serena-tools'
$overlay = Join-Path $toolRoot 'recovery-overlay'
$serenaHome = Join-Path $toolRoot 'recovery-run'
$python = Join-Path $env:APPDATA 'uv\tools\serena-agent\Scripts\python.exe'
$serena = (Get-Command serena -ErrorAction Stop).Source
$node = (Get-Command node -ErrorAction Stop).Source
$pyrightServer = Join-Path $toolRoot 'node_modules\pyright\langserver.index.js'
$files = @('api_pool.py', '.gitignore', '.serena\project.yml')

if (Test-Path -LiteralPath $overlay) {
    throw "Refusing to reuse existing overlay: $overlay"
}
if (Test-Path -LiteralPath $serenaHome) {
    throw "Refusing to reuse existing Serena home: $serenaHome"
}
foreach ($path in @($python, $pyrightServer)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required local tool is missing: $path"
    }
}
foreach ($relativePath in $files) {
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot $relativePath) -PathType Leaf)) {
        throw "Required overlay source is missing: $relativePath"
    }
}

New-Item -ItemType Directory -Path $overlay | Out-Null
try {
    foreach ($relativePath in $files) {
        $destination = Join-Path $overlay $relativePath
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        Copy-Item -LiteralPath (Join-Path $projectRoot $relativePath) -Destination $destination
    }

    $manifest = foreach ($relativePath in $files) {
        $sourcePath = Join-Path $projectRoot $relativePath
        $copyPath = Join-Path $overlay $relativePath
        $sourceHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $sourcePath).Hash
        $copyHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $copyPath).Hash
        if ($sourceHash -ne $copyHash) {
            throw "Overlay hash mismatch: $relativePath"
        }
        [pscustomobject]@{
            path = $relativePath.Replace('\', '/')
            source_sha256 = $sourceHash
            overlay_sha256 = $copyHash
        }
    }
    $manifestPath = Join-Path $toolRoot 'recovery-manifest.json'
    ConvertTo-Json -InputObject $manifest -Depth 3 | Set-Content -LiteralPath $manifestPath -Encoding utf8

    New-Item -ItemType Directory -Path $serenaHome | Out-Null
    Push-Location $overlay
    try {
        $env:SERENA_HOME = $serenaHome
        $env:UV_OFFLINE = '1'
        & $serena init
        if ($LASTEXITCODE -ne 0) {
            throw "Fresh Serena initialization failed with exit code $LASTEXITCODE"
        }
        & $python (Join-Path $PSScriptRoot 'serena_recovery_prepare_home.py') $serenaHome $overlay $node $pyrightServer
        if ($LASTEXITCODE -ne 0) {
            throw "Fresh Serena configuration failed with exit code $LASTEXITCODE"
        }

        & $serena project index-file api_pool.py .
        if ($LASTEXITCODE -ne 0) {
            throw "Isolated Serena CLI indexing failed with exit code $LASTEXITCODE"
        }
        $env:SERENA_TEST_PROJECT = $overlay
        $env:SERENA_TEST_COMMAND = $serena
        & $python (Join-Path $PSScriptRoot 'serena_recovery_mcp_check.py')
        if ($LASTEXITCODE -ne 0) {
            throw "Isolated Serena MCP lookup failed with exit code $LASTEXITCODE"
        }
    }
    finally {
        Pop-Location
    }
}
finally {
    foreach ($temporaryPath in @($overlay, $serenaHome)) {
        if ((Test-Path -LiteralPath $temporaryPath -PathType Container) -and
            -not (Get-Item -LiteralPath $temporaryPath).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint) -and
            (Resolve-Path -LiteralPath $temporaryPath).Path.StartsWith($toolRoot, [StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $temporaryPath -Recurse -Force
        }
    }
}
