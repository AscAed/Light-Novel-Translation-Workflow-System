$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$modules = Join-Path $root '.codex\claude-mem-tools\node_modules'
$treeSitter = Join-Path $modules 'tree-sitter-cli'
$server = Join-Path $env:USERPROFILE '.codex\plugins\cache\claude-mem-local\claude-mem\17.2.4\scripts\mcp-server.cjs'
if (-not (Test-Path -LiteralPath (Join-Path $treeSitter 'tree-sitter.exe') -PathType Leaf)) {
    throw 'Project-local tree-sitter.exe is missing; see docs/workspace-tools.md.'
}
if (-not (Test-Path -LiteralPath (Join-Path $modules 'tree-sitter-python\package.json') -PathType Leaf)) {
    throw 'Project-local tree-sitter-python is missing; see docs/workspace-tools.md.'
}
if (-not (Test-Path -LiteralPath $server -PathType Leaf)) {
    throw 'Claude-Mem 17.2.4 MCP server is missing; see docs/workspace-tools.md.'
}
$env:PATH = "$treeSitter;$env:PATH"
$env:NODE_PATH = if ($env:NODE_PATH) { "$modules;$env:NODE_PATH" } else { $modules }
& node $server
exit $LASTEXITCODE
