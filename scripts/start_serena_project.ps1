$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$serena = Join-Path $env:USERPROFILE '.local\bin\serena.exe'
if (-not (Test-Path -LiteralPath $serena -PathType Leaf)) {
    $command = Get-Command serena -ErrorAction SilentlyContinue
    if (-not $command) {
        throw 'Serena is missing; see docs/workspace-tools.md.'
    }
    $serena = $command.Source
}
$env:SERENA_HOME = Join-Path $root '.codex\serena-home'
Set-Location -LiteralPath $root
& $serena start-mcp-server --context codex --agent-interface tools --project-from-cwd --enable-web-dashboard false --enable-gui-log-window false
exit $LASTEXITCODE
