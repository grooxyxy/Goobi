"""Actual MCP SDK with stdio. Set GOOBI_ENGINES to the verified CLI directory."""

import json, asyncio, tempfile, os, sys, base64, io
from pathlib import Path
from PIL import Image
from mcp import ClientSession, stdio_client, StdioServerParameters


async def test():
    with tempfile.TemporaryDirectory() as d:
        config = StdioServerParameters(
            command=sys.executable,
            args=["-B", str(Path(__file__).with_name("server.py"))],
            env={
                "GOOBI_WORK": d,
                "GOOBI_ENGINES": os.environ["GOOBI_ENGINES"],
                "OPENBLAS_NUM_THREADS": "1",
            },
        )
        async with stdio_client(config) as rw, ClientSession(*rw[:2]) as c:
            await c.initialize()
            names = {t.name for t in (await c.list_tools()).tools}
            print(names)
            assert {
                "forge_catalog",
                "forge_build",
                "forge_inspect",
                "forge_preview",
                "forge_send",
            } <= names

            async def ask(n, err=False, **kw):
                r = await c.call_tool("forge_" + n, kw)
                assert bool(r.is_error) == err, (n, str(r.content[0])[:240])
                if not err:
                    return json.loads(r.content[0].text)

            assert "track" in (await ask("catalog"))["kits"]
            q = await ask(
                "build",
                project="Test",
                changes=[dict(id="R", kit="track"), dict(id="P", kit="panel")],
            )
            assert q["revision"] == 1 and q["meshes"] == 2
            assert (
                await ask(
                    "build",
                    project="Test",
                    base=1,
                    changes=[dict(id="R", params={"count": 10})],
                )
            )["changed"] == ["R"]
            assert (await ask("inspect", project="Test", component="P"))["components"][
                "P"
            ]["holes"] == 6
            await ask(
                "build",
                True,
                project="Test",
                changes=[{"id": "R", "pipe": 'x=load("hidden")'}],
                base=2,
            )
            assert (await ask("inspect", project="Test"))["revision"] == 2
            r = await c.call_tool("forge_preview", dict(project="Test", revision=2))
            assert not r.is_error, str(r.content[0])[:350]
            im = Image.open(io.BytesIO(base64.b64decode(r.content[0].data)))
            assert im.width == 480
            await ask(
                "send",
                True,
                project="Test",
                revision=2,
                action="create",
                session="demo",
                scene_id=1,
                fingerprint="1" * 64,
                confirm=True,
            )
            print(
                "PASS MCP: catalog, build, patch, reject, inspect, PNG, send off by default"
            )


if __name__ == "__main__":
    asyncio.run(test())
