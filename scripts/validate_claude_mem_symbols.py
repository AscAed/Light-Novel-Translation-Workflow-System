"""Check Claude-Mem symbol extraction on synthetic data using an isolated PATH."""

import asyncio
import os
from pathlib import Path
import tempfile

from mcp import ClientSession, StdioServerParameters, stdio_client


async def main():
    root = Path(__file__).resolve().parent.parent
    binary_dir = root / ".codex/claude-mem-tools/node_modules/tree-sitter-cli"
    executable = binary_dir / "tree-sitter.exe"
    if not executable.is_file():
        raise SystemExit("Project-local tree-sitter.exe is missing")

    server = (
        Path.home()
        / ".codex/plugins/cache/claude-mem-local/claude-mem/17.2.4/scripts/mcp-server.cjs"
    )
    if not server.is_file():
        raise SystemExit("Expected Claude-Mem MCP server is missing")

    with tempfile.TemporaryDirectory(prefix="claude-mem-symbol-check-") as temp:
        sample = Path(temp) / "sample.py"
        sample.write_text("def synthetic_workspace_probe():\n    return 42\n", encoding="utf-8")
        node_modules = str(binary_dir.parent)
        params = StdioServerParameters(
            command="node",
            args=[str(server)],
            cwd=temp,
            env={
                **os.environ,
                "PATH": str(binary_dir) + os.pathsep + os.environ["PATH"],
                "NODE_PATH": node_modules + os.pathsep + os.environ.get("NODE_PATH", ""),
            },
        )
        with open(os.devnull, "w") as errors:
            async with stdio_client(params, errlog=errors) as streams:
                async with ClientSession(streams[0], streams[1]) as session:
                    await session.initialize()
                    checks = (
                        ("smart_outline", {"file_path": str(sample)}),
                        ("smart_search", {"query": "synthetic_workspace_probe", "path": temp}),
                    )
                    for tool, arguments in checks:
                        result = await session.call_tool(
                            tool, arguments, read_timeout_seconds=60
                        )
                        text = "\n".join(getattr(item, "text", "") for item in result.content)
                        if result.is_error or "symbol extraction is unavailable" in text.lower():
                            raise RuntimeError(f"{tool} failed: {text[:1000]}")
                        if "synthetic_workspace_probe" not in text or "sample.py" not in text:
                            raise RuntimeError(f"{tool} did not find the symbol: {text[:1000]}")
                        print(f"Claude-Mem {tool}: synthetic_workspace_probe in sample.py")


if __name__ == "__main__":
    asyncio.run(main())
