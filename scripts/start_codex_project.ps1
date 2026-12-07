$ErrorActionPreference = 'Stop'
$CodexArgs = $args
$root = Split-Path -Parent $PSScriptRoot
$modules = Join-Path $root '.codex\claude-mem-tools\node_modules'
$treeSitter = Join-Path $modules 'tree-sitter-cli'
if (-not (Test-Path -LiteralPath (Join-Path $treeSitter 'tree-sitter.exe') -PathType Leaf)) {
    throw 'Project-local tree-sitter.exe is missing; see docs/workspace-tools.md.'
}
if (-not (Test-Path -LiteralPath (Join-Path $modules 'tree-sitter-python\package.json') -PathType Leaf)) {
    throw 'Project-local tree-sitter-python is missing; see docs/workspace-tools.md.'
}

$previousPath = $env:PATH
$previousNodePath = $env:NODE_PATH
try {
    $env:PATH = "$treeSitter;$previousPath"
    $env:NODE_PATH = if ($previousNodePath) { "$modules;$previousNodePath" } else { $modules }
    Push-Location -LiteralPath $root
    try {
        & codex @CodexArgs
        $exitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    $env:PATH = $previousPath
    $env:NODE_PATH = $previousNodePath
}
if ($exitCode) { exit $exitCode }
