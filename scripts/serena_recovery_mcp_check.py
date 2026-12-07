import asyncio
import os
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client


async def main():
    root = Path(os.environ["SERENA_TEST_PROJECT"]).resolve()
    params = StdioServerParameters(
        command=os.environ["SERENA_TEST_COMMAND"],
        args=[
            "start-mcp-server",
            "--context", "codex",
            "--agent-interface", "tools",
            "--project-from-cwd",
            "--enable-web-dashboard", "false",
            "--enable-gui-log-window", "false",
        ],
        env={
            "SERENA_HOME": str(Path(os.environ["SERENA_HOME"]).resolve()),
            "UV_OFFLINE": "1",
        },
        cwd=root,
    )
    with open(os.devnull, "w") as errors:
        async with stdio_client(params, errlog=errors) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert any(tool.name == "find_symbol" for tool in tools.tools)
                result = await session.call_tool(
                    "find_symbol",
                    {"name_path_pattern": "resolve_pool_route", "relative_path": "api_pool.py"},
                    read_timeout_seconds=90,
                )
                text = "\n".join(getattr(item, "text", "") for item in result.content)
                if result.is_error or "resolve_pool_route" not in text or "api_pool.py" not in text:
                    raise RuntimeError(f"Symbol lookup failed: {text[:1000]}")
                print("MCP find_symbol: resolve_pool_route in api_pool.py")


asyncio.run(main())
